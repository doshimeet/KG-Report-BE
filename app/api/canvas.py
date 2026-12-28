"""The canvas: page and widget layout, undo of a delete, and the versions of a report and of a widget."""
from fastapi import APIRouter
from sqlalchemy import select, update

from app import compute, db, ids, usage, verifier
from app.api.pages import open_for_layout
from app.api.reports import own_report
from app.api.widgets import editable, own_widget, save_edit
from app.auth import Caller
from app.api.data import unavailable
from app.errors import Failure, Problem, invalid
from app.schemas import (AppSettings, DraftEdit, Page, PageEdit, Places, Report, ReportLayout, Spent, VersionDetail, Widget, WidgetPatch,
                         WidgetVersion)
from app.schemas_data import PlaceComputation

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


@router.put("/reports/{id}/places")
def save_places(id: str, body: Places, user: Caller, session: db.Db) -> Places:
    """Keeps the IDs of the pages and the sections of the canvas, by widget, and the address of each page. It changes
    nothing the author wrote, so row_version and updated_at stay as they are."""
    report = own_report(session, user, id)
    open_for_layout(report)
    have = {widget.id for page in report.pages for widget in page.widgets}
    places = {id: place.model_dump() for id, place in body.places.items() if id in have}
    page_paths = report.page_paths if body.page_paths is None else body.page_paths
    session.execute(update(db.Report).where(db.Report.id == report.id).values(places=places, page_paths=page_paths)
                    .execution_options(synchronize_session=False))
    session.commit()
    return {"places": places, "page_paths": page_paths}


@router.put("/reports/{id}/settings")
def save_settings(id: str, body: AppSettings, user: Caller, session: db.Db) -> AppSettings:
    """Saves the settings of the application the report is published as, all of them at once. row_version stays as it is,
    so an edit of a widget made meanwhile is still taken."""
    report = own_report(session, user, id)
    if report.status == "finalised":
        raise Problem(409, "wrong-state", "The settings cannot be changed now", "The report is finalised.")
    chosen = body.model_dump(exclude_none=True)
    session.execute(update(db.Report).where(db.Report.id == report.id).values(settings=chosen, updated_at=db.now())
                    .execution_options(synchronize_session=False))
    session.commit()
    return chosen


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


@router.put("/widgets/{id}/computation")
def place_computation(id: str, body: PlaceComputation, user: Caller, session: db.Db) -> Widget:
    """Has a widget show what is worked out from the figures of one element, or its own figures again. The figures of the element stay as they
    are and so does row_version. The computation is worked out again whenever they change, and taken out when they are gone."""
    widget, report = own_widget(session, user, id)
    editable(widget, report)
    elements = ids.elements(widget)
    element = body.element_id or (next(iter(elements)) if len(elements) == 1 else None)
    if element not in elements:
        raise invalid([{"field": "element_id", "message": "Name an element of this widget."}])
    kept = {key: one for key, one in (widget.computed or {}).items() if key != element}
    if body.computation:
        asked = body.computation.model_dump(by_alias=True)
        shown = {claim for claim, _ in verifier.marks(elements[element])}
        if not asked["claim_ids"] or not shown.issuperset(asked["claim_ids"]):
            raise invalid([{"field": "computation.claim_ids", "message": "Name figures that the element shows."}])
        rows = {row.id: row for row in report.claim_rows}
        try:
            kept[element], made = compute.compute(report.id, asked, [rows[one].data for one in dict.fromkeys(asked["claim_ids"]) if one in rows])
        except Failure as error:
            raise unavailable(error)
        report.claim_rows.extend(db.Claim(id=claim["id"], report_id=report.id, data=claim) for claim in made if claim["id"] not in rows)
    widget.computed = kept or None
    verifier.run(report)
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
            "verified": version.verified, "checks": version.checks, "report": ids.upgraded(version.snapshot["report"]),
            "claims": [ids.typed(claim) for claim in version.snapshot["claims"]]}


@router.post("/versions/{id}/open")
def open_version(id: str, user: Caller, session: db.Db) -> dict:
    """The report as it was in this version, to look at. It changes nothing: the report keeps its own state."""
    return ids.upgraded(own_version(session, user, id)[0].snapshot["report"])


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
                        "created_at": version.created_at, "widget": ids.identified(found)})
    return out
