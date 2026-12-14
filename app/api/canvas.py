"""The canvas: page and widget layout, undo of a delete, and the versions of a report and of a widget."""
from fastapi import APIRouter
from sqlalchemy import select

from app import db, usage, verifier
from app.api.pages import open_for_layout
from app.api.reports import own_report
from app.api.widgets import editable, own_widget, save_edit
from app.auth import Caller
from app.errors import Problem, invalid
from app.schemas import (DraftEdit, Page, PageEdit, Report, ReportLayout, Spent, VersionDetail, Widget, WidgetPatch,
                         WidgetVersion)

router = APIRouter()


def own_version(session, user, id: str) -> tuple[db.Version, db.Report]:
    version = session.get(db.Version, id)
    if version is None:
        raise Problem(404, "not-found", "Version not found", "No version has this ID.")
    return version, own_report(session, user, version.report_id)


@router.patch("/pages/{id}")
def edit_page(id: str, body: PageEdit, user: Caller, session: db.Db) -> Page:
    """Renames a page, sets its columns or moves it to another place in the report."""
    page = session.get(db.Page, id)
    if page is None:
        raise Problem(404, "not-found", "Page not found", "No page has this ID.")
    report = own_report(session, user, page.report_id)
    open_for_layout(report)
    if body.title:
        page.title = body.title
    if body.columns:
        page.columns = body.columns
    if body.position is not None:
        order = [other for other in report.pages if other.id != page.id]
        order.insert(min(body.position, len(order)), page)
        for position, other in enumerate(order):
            other.position = position
        report.pages = order
    report.updated_at = db.now()
    session.commit()
    return page


@router.patch("/reports/{id}/layout")
def edit_report_layout(id: str, body: ReportLayout, user: Caller, session: db.Db) -> Report:
    """Puts the pages in the order sent. Every page of the report must be named once."""
    report = own_report(session, user, id)
    open_for_layout(report)
    have, sent = {page.id: page for page in report.pages}, [page.id for page in body.pages]
    if sorted(sent) != sorted(have):
        raise invalid([{"field": "pages", "message": "Send every page of the report once, in the order you want."}])
    for position, page_id in enumerate(sent):
        have[page_id].position = position
    report.pages = [have[page_id] for page_id in sent]
    report.updated_at = db.now()
    session.commit()
    return report


@router.patch("/widgets/{id}")
def edit_widget(id: str, body: WidgetPatch, user: Caller, session: db.Db) -> Widget:
    """Changes the title, the width or the layout of a widget. The content stays, so no new version of the widget is made."""
    widget, report = own_widget(session, user, id)
    open_for_layout(report)
    if body.title:
        widget.title = body.title
    if body.width:
        widget.width = body.width
    if body.layout:
        # Merged: what is not sent stays. A value of null removes it.
        widget.layout = {**(widget.layout or {}), **body.layout.model_dump(exclude_unset=True)}
        widget.layout = {key: value for key, value in widget.layout.items() if value is not None}
    report.updated_at = db.now()
    session.commit()
    return widget


@router.put("/widgets/{id}/draft")
def replace_draft(id: str, body: DraftEdit, user: Caller, session: db.Db) -> Widget:
    """The same as PATCH /widgets/{id}/draft: saves what the author changed in the content of the widget."""
    return save_edit(id, body, user, session)


@router.post("/pages/{id}/widgets/{widget_id}/restore", status_code=201)
def restore_widget(id: str, widget_id: str, user: Caller, session: db.Db) -> Widget:
    """Puts a widget back that DELETE /pages/{id}/widgets/{widget_id} took off, at the place it had."""
    gone = session.get(db.DeletedWidget, widget_id)
    page = session.get(db.Page, id)
    if gone is None or page is None or gone.page_id != id:
        raise Problem(404, "not-found", "Widget not found", "Nothing was deleted from this page with this ID.")
    report = own_report(session, user, page.report_id)
    if report.status != "draft":
        raise Problem(409, "wrong-state", "The widget cannot be put back now", f"The report is in status {report.status}.")
    widget = db.Widget(id=gone.id, page_id=page.id, position=0, **{key: value for key, value in gone.data.items() if key != "id"})
    page.widgets.insert(min(gone.position, len(page.widgets)), widget)
    for position, other in enumerate(page.widgets):
        other.position = position
    session.delete(gone)
    session.flush()
    session.expire(report)
    verifier.run(report)
    report.updated_at = db.now()
    session.commit()
    return widget


@router.get("/versions/{id}")
def read_version(id: str, user: Caller, session: db.Db) -> VersionDetail:
    """One version with the report as it was and the claims it was written from."""
    version, _ = own_version(session, user, id)
    return {"id": version.id, "number": version.number, "event": version.event, "created_at": version.created_at,
            "verified": version.verified, "checks": version.checks, "report": version.snapshot["report"],
            "claims": version.snapshot["claims"]}


@router.post("/versions/{id}/open")
def open_version(id: str, user: Caller, session: db.Db) -> dict:
    """The report as it was in this version, to look at. It changes nothing: the report keeps its own state."""
    return own_version(session, user, id)[0].snapshot["report"]


@router.get("/versions/{id}/cost")
def version_cost(id: str, user: Caller, session: db.Db) -> Spent:
    """What the AI model was used for on the report up to this version."""
    version, report = own_version(session, user, id)
    return usage.spent(session, db.Usage.report_id == report.id, db.Usage.created_at <= version.created_at)


@router.get("/widgets/{id}/versions")
def widget_versions(id: str, user: Caller, session: db.Db) -> list[WidgetVersion]:
    """The widget as it was in each version of its report, newest first."""
    widget, report = own_widget(session, user, id)
    out = []
    for version in reversed(report.versions):
        found = next((w for page in version.snapshot["report"]["pages"] for w in page["widgets"] if w["id"] == widget.id), None)
        if found:
            out.append({"version": {"id": version.id, "number": version.number, "event": version.event},
                        "created_at": version.created_at, "widget": found})
    return out
