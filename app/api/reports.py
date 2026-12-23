"""Reports: create one from an intake, list the caller's own, read one, and plan and edit its outline."""
import logging

from urllib.parse import quote

from fastapi import APIRouter, Request, Response
from sqlalchemy import select

from app import catalog, checks, db, files, model, queue, structure, suggest, usage, verifier, versions
from app.auth import Caller
from app.errors import Problem, invalid
from app.export_formats import CONTENT_TYPES
from app.schemas import (CreateReport, ExportAccepted, ExportOut, ExportRequest, Intake, JobAccepted, OutlineEdit, PageOfWidgets, Report, ReportSummary, ReportTitle,
                         SectionsAccepted, SectionsEdit, Suggestion, Version)

router = APIRouter()
log = logging.getLogger(__name__)


def not_in_the_catalog(intake: Intake) -> list[dict]:
    errors = []
    kind = next((t for t in catalog.REPORT_TYPES if t.id == intake.report_type and t.enabled), None)
    if kind is None:
        errors.append({"field": "intake.report_type", "message": "This report type is not available."})
    elif len(intake.economies) < kind.min_economies:
        errors.append({"field": "intake.economies",
                       "message": f"This report type needs at least {kind.min_economies} economies."})
    on = {source.id for source in catalog.SOURCES if source.enabled}
    if any(indicator.source not in on for indicator in intake.indicators):
        errors.append({"field": "intake.indicators", "message": "This data source is not available."})
    if not any((p.id, p.version) == (intake.persona.id, intake.persona.version) for p in catalog.PERSONAS):
        errors.append({"field": "intake.persona", "message": "This preset or version does not exist."})
    chips = {chip.id: chip for chip in catalog.SOURCE_CHIPS}
    for position, chosen in enumerate(intake.sources):
        if chosen not in chips:
            errors.append({"field": f"intake.sources.{position}", "message": "This source is not available."})
        elif intake.external_publishing and chips[chosen].access == "internal":
            errors.append({"field": f"intake.sources.{position}",
                           "message": "This source is internal, so a report that uses it is not for external publishing."})
    templates = {template.id: template for template in catalog.PAGE_TEMPLATES}
    for position, choice in enumerate(intake.pages or []):
        if isinstance(choice, PageOfWidgets):
            errors += [{"field": f"intake.pages.{position}.widgets.{at}.indicator",
                        "message": "This indicator is not among those of the request."}
                       for at, widget in enumerate(choice.widgets)
                       if any(one and one not in intake.indicators for one in (widget.indicator, *(element.indicator for element in widget.elements)))]
        elif choice.template not in templates:
            errors.append({"field": f"intake.pages.{position}.template", "message": "This page template does not exist."})
        elif choice.layout not in templates[choice.template].layouts:
            errors.append({"field": f"intake.pages.{position}.layout", "message": "This template does not offer this layout."})
    return errors + unknown_sections(intake.sections, "intake.sections")


def unknown_sections(sections, field: str) -> list[dict]:
    return [{"field": f"{field}.{position}.id", "message": "This section does not exist."} for position, section in enumerate(sections or [])
            if section.id != structure.FINDINGS and not section.id.startswith(structure.OWN) and structure.known(section.id) is None]


def own_report(session, user, id: str, deleted: bool = False) -> db.Report:
    row = session.get(db.Report, id)
    # Another author's report answers like one that does not exist. So does a deleted one, until it is restored.
    if row is None or row.owner_id != user.id or bool(row.deleted_at) != deleted:
        raise Problem(404, "not-found", "Report not found", "No report has this ID.")
    return row


def needs_model() -> None:
    if not model.on():
        raise Problem(503, "model-unavailable", "No AI model is set up", "This request needs the AI model.")


def start_job(session, request: Request, report: db.Report, kind: str, total: int, status: str,
              widget: db.Widget | None = None, instruction: str | None = None, export: db.Export | None = None) -> dict:
    """Stores a job for the report, moves the report to status and puts the job's message on the queue.

    With a widget the job works on that widget alone.
    """
    if kind in usage.AI_WORK and model.on():
        usage.allow(session, report.owner_id)
    now = db.now()
    job = db.Job(id=db.new_id("job"), report_id=report.id, owner_id=report.owner_id, kind=kind, status="queued",
                 done=0, total=total, sent=False, correlation_id=request.state.correlation_id,
                 widget_id=widget and widget.id, instruction=instruction, export_id=export and export.id,
                 created_at=now, updated_at=now)
    session.add(job)
    report.status, report.updated_at = status, now
    # Stored before the message is sent, so the worker always finds the job it is told about.
    session.commit()
    try:
        queue.send(kind, job.id)
        job.sent = True
        session.commit()
    except Exception as error:
        # The job stays stored as not sent. The worker sends its message once the queue answers again.
        session.rollback()
        log.warning("job %s waits: the queue at %s cannot be used: %s", job.id, queue.address(),
                    " ".join(str(error).split()))
    return {"job_id": job.id}


@router.get("/reports")
def list_reports(user: Caller, session: db.Db) -> list[ReportSummary]:
    newest_first = select(db.Report).where(db.Report.owner_id == user.id, db.Report.deleted_at.is_(None)) \
        .order_by(db.Report.updated_at.desc())
    return session.scalars(newest_first).all()


@router.post("/reports", status_code=201)
def create_report(body: CreateReport, user: Caller, session: db.Db) -> Report:
    if errors := not_in_the_catalog(body.intake):
        raise invalid(errors)
    now = db.now()
    row = db.Report(id=db.new_id("rep"), owner_id=user.id, owner_name=user.name,
                    title=body.title or body.intake.request[:80], status="intake",
                    created_at=now, updated_at=now, intake=body.intake.model_dump(by_alias=True))
    session.add(row)
    session.commit()
    return row


@router.get("/reports/{id}")
def read_report(id: str, user: Caller, session: db.Db) -> Report:
    return own_report(session, user, id)


@router.patch("/reports/{id}")
def rename_report(id: str, body: ReportTitle, user: Caller, session: db.Db) -> Report:
    """Gives the report another title. A finalised report keeps the one it was finalised with."""
    report = own_report(session, user, id)
    if report.status == "finalised":
        raise Problem(409, "wrong-state", "The report cannot be renamed now", "The report is finalised.")
    report.title, report.updated_at = body.title, db.now()
    session.commit()
    return report


@router.delete("/reports/{id}", status_code=204)
def delete_report(id: str, user: Caller, session: db.Db):
    """Takes the report off the list. It is kept, so that POST /reports/{id}/restore brings it back (Undo)."""
    report = own_report(session, user, id)
    if report.status in ("planning", "generating"):
        raise Problem(409, "wrong-state", "The report cannot be deleted now", f"A job runs on the report (status {report.status}).")
    report.deleted_at = db.now()
    session.commit()


@router.post("/reports/{id}/restore")
def restore_report(id: str, user: Caller, session: db.Db) -> Report:
    report = own_report(session, user, id, deleted=True)
    report.deleted_at = None
    session.commit()
    return report


@router.get("/reports/{id}/versions")
def list_versions(id: str, user: Caller, session: db.Db) -> list[Version]:
    return own_report(session, user, id).versions


@router.post("/reports/{id}/finalise")
def finalise(id: str, user: Caller, session: db.Db) -> Version:
    """Closes the report: a version that never changes, and no more edits."""
    report = own_report(session, user, id)
    widgets = [widget for page in report.pages for widget in page.widgets]
    if report.status != "draft" or any(widget.state == "generating" or widget.proposal for widget in widgets):
        raise Problem(409, "wrong-state", "The report cannot be finalised now",
                      f"The report is in status {report.status}. A draft is finalised when no job runs on a widget "
                      "and no proposal waits for an answer.")
    for widget in widgets:
        if widget.state == "draft":
            widget.state = "finalised"
    report.status, report.updated_at = "finalised", db.now()
    version = versions.create(report, "finalised")
    checks.run(version)
    session.commit()
    return version


@router.post("/versions/{id}/exports", status_code=202)
def start_export(id: str, request: Request, user: Caller, session: db.Db, body: ExportRequest | None = None) -> ExportAccepted:
    """Starts the job that makes a file of one version: pdf (the default), html, docx or pptx."""
    kind = body.format if body else "pdf"
    version = session.get(db.Version, id)
    if version is None:
        raise Problem(404, "not-found", "Version not found", "No version has this ID.")
    report = own_report(session, user, version.report_id)
    if catalog.CHECKS.enforce and (version.checks or {}).get("decision") == "fail":
        raise Problem(409, "checks-blocking", "The checks stop this export",
                      "A check with a blocking finding stops the export of this version. The findings are in the "
                      "run of the checks.", run_id=version.checks["run_id"])
    export = db.Export(id=db.new_id("exp"), report_id=report.id, version_id=version.id, status="queued",
                       file_name=f"{report.title} v{version.number}.{kind}", created_at=db.now(), format=kind)
    export.name = f"{export.id}.{kind}"
    session.add(export)
    return {"export_id": export.id, **start_job(session, request, report, "export", 1, report.status, export=export)}


@router.get("/exports/{id}")
def read_export(id: str, user: Caller, session: db.Db) -> ExportOut:
    """The state of one export: queued, ready or failed."""
    export = session.get(db.Export, id)
    if export is None:
        raise Problem(404, "not-found", "Export not found", "No export has this ID.")
    own_report(session, user, export.report_id)
    return {"id": export.id, "version_id": export.version_id, "status": export.status, "format": export.format or "pdf",
            "file_name": export.file_name, "size_bytes": export.size, "created_at": export.created_at}


@router.get("/exports/{id}/download")
def download(id: str, user: Caller, session: db.Db) -> Response:
    export = session.get(db.Export, id)
    if export is None:
        raise Problem(404, "not-found", "Export not found", "No export has this ID.")
    own_report(session, user, export.report_id)
    if export.status != "ready":
        raise Problem(409, "wrong-state", "The file is not there yet", f"The export is {export.status}.")
    name = quote(export.file_name)
    return Response(files.get(export.name), media_type=CONTENT_TYPES[export.format or "pdf"],
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{name}"})


@router.post("/reports/{id}/outline", status_code=202)
def start_plan_job(id: str, request: Request, user: Caller, session: db.Db) -> JobAccepted:
    report = own_report(session, user, id)
    if report.status not in ("intake", "outline"):
        raise Problem(409, "wrong-state", "The report cannot be planned now",
                      f"The report is in status {report.status}. Planning starts from intake or outline.")
    return start_job(session, request, report, "plan", 1, "planning")


@router.post("/reports/{id}/generate", status_code=202)
def start_generate_job(id: str, request: Request, user: Caller, session: db.Db) -> JobAccepted:
    report = own_report(session, user, id)
    if report.status != "outline":
        raise Problem(409, "wrong-state", "The report cannot be generated now",
                      f"The report is in status {report.status}. Generating starts from outline.")
    total = sum(len(page.widgets) for page in report.pages)
    return start_job(session, request, report, "generate", total, "generating")


def lay_out(session, request: Request, report: db.Report, sections: list[dict], rewrite: bool = False) -> str | None:
    """Puts the sections around the widgets of a draft and starts the job that writes the new ones. Gives the job, or None when nothing is to be written."""
    report.intake = {**report.intake, "sections": sections or None}
    added = {widget.id for widget in structure.place(report, sections)}
    waiting = [widget for page in report.pages for widget in page.widgets
               if widget.section and (rewrite or widget.id in added or widget.content is None)]
    for widget in waiting:
        widget.state, widget.stage = "generating", "write"
        if widget.content is not None:
            widget.row_version += 1
    report.updated_at = db.now()
    if waiting:
        return start_job(session, request, report, "sections", len(waiting), "draft")["job_id"]
    verifier.run(report)
    session.commit()
    return None


@router.put("/reports/{id}/sections")
def save_sections(id: str, body: SectionsEdit, request: Request, user: Caller, session: db.Db) -> SectionsAccepted:
    """Makes a draft an organized report: puts the sections around its widgets, in the order sent, and starts a job that writes them.

    Send all the sections the report is to have. findings marks the place of the widgets. One the report has keeps its text, unless rewrite is
    true. One that is left out is removed with its text. The widgets are not changed.
    """
    report = own_report(session, user, id)
    widgets = [widget for page in report.pages for widget in page.widgets]
    if report.status != "draft" or any(widget.state == "generating" or widget.section and widget.proposal for widget in widgets):
        raise Problem(409, "wrong-state", "The sections cannot be changed now",
                      f"The report is in status {report.status}. The sections of a draft are changed when no job runs on it and no "
                      "section has a proposal that waits for an answer.")
    if errors := unknown_sections(body.sections, "sections"):
        raise invalid(errors)
    if body.sections and not structure.shown(report):
        raise Problem(409, "wrong-state", "There is nothing to write about", "Add a widget to the report first.")
    job_id = lay_out(session, request, report, [section.model_dump(exclude_none=True) for section in body.sections], body.rewrite)
    return {"report": report, "job_id": job_id}


@router.post("/reports/{id}/suggestions", status_code=202)
def start_suggest_job(id: str, request: Request, user: Caller, session: db.Db) -> JobAccepted:
    """Asks the AI model which widgets are worth adding to a draft. The job ends with a list to read."""
    report = own_report(session, user, id)
    if report.status != "draft":
        raise Problem(409, "wrong-state", "Nothing can be suggested now",
                      f"The report is in status {report.status}. Widgets are suggested for a draft.")
    needs_model()
    return start_job(session, request, report, "suggest", 1, "draft")


@router.get("/reports/{id}/suggestions")
def list_suggestions(id: str, user: Caller, session: db.Db) -> list[Suggestion]:
    """What the last run suggested, without what the report has since taken."""
    report = own_report(session, user, id)
    last = session.scalars(select(db.Suggestion).where(db.Suggestion.report_id == report.id)
                           .order_by(db.Suggestion.id.desc())).first()
    have = suggest.shown(report)
    return [item for item in last.items if (item["type"], suggest.key(item["indicator"])) not in have] if last else []


@router.put("/reports/{id}/outline")
def save_outline(id: str, body: OutlineEdit, user: Caller, session: db.Db) -> Report:
    report = own_report(session, user, id)
    if report.status != "outline":
        raise Problem(409, "wrong-state", "The outline cannot be changed now",
                      f"The report is in status {report.status}. The outline can be changed in status outline.")
    if body.row_version != report.row_version:
        raise Problem(409, "stale-write", "The report changed since it was loaded",
                      f"Row version {body.row_version} was sent and the stored version is {report.row_version}. "
                      "Load the report again and reapply the edit.", current_row_version=report.row_version)
    pages = {page.id: page for page in report.pages}
    widgets = {widget.id: widget for page in report.pages for widget in page.widgets}
    errors, seen = [], set()
    for p, page in enumerate(body.pages):
        if page.id not in pages:
            errors.append({"field": f"pages.{p}.id", "message": "This page is not in the report."})
        for w, widget in enumerate(page.widgets):
            if widget.id not in widgets:
                errors.append({"field": f"pages.{p}.widgets.{w}.id", "message": "This widget is not in the report."})
            elif widget.id in seen:
                errors.append({"field": f"pages.{p}.widgets.{w}.id", "message": "This widget is in the request twice."})
            seen.add(widget.id)
    if not errors and not seen:
        errors.append({"field": "pages", "message": "Keep at least one widget."})
    if errors:
        raise invalid(errors)
    for p, page in enumerate(body.pages):
        pages[page.id].position = p
        # A widget that is in no page of the request is deleted.
        pages[page.id].widgets = [widgets[widget.id] for widget in page.widgets]
        for w, widget in enumerate(page.widgets):
            widgets[widget.id].position = w
    report.updated_at = db.now()
    session.commit()
    return report
