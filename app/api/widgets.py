"""Widgets: read one, and save what the author changed by hand. Every save runs the check again."""
from fastapi import APIRouter, Request, Response
from pydantic import ValidationError
from sqlalchemy import select

from app import db, plan, verifier
from app.api.reports import needs_model, own_report, start_job
from app.auth import Caller
from app.errors import Failure, Problem, invalid
from app.api.images import own_image
from app.schemas import (Assist, ChartEdit, Created, DraftEdit, ImageEdit, JobAccepted, NewWidget, Proposal,
                         TextContent, Widget)

router = APIRouter()


def own_widget(session, user, id: str) -> tuple[db.Widget, db.Report]:
    widget = session.get(db.Widget, id)
    report = widget and session.get(db.Report, session.get(db.Page, widget.page_id).report_id)
    # Another author's widget answers like one that does not exist.
    if widget is None or report.owner_id != user.id:
        raise Problem(404, "not-found", "Widget not found", "No widget has this ID.")
    return widget, report


def parsed(model, value, field: str):
    try:
        return model.model_validate(value)
    except ValidationError as error:
        raise invalid([{"field": ".".join([field, *map(str, e["loc"])]), "message": e["msg"]} for e in error.errors()])


def change(widget: db.Widget, title: str | None, content: dict | None, session=None, user=None) -> None:
    """Puts a new title or new content on a widget. What the author may change depends on the type. A picture
    is checked to be one of the author's own, so session and user are needed to change one."""
    if title:
        widget.title = title
    if content is None:
        return
    if widget.type == "narrative":
        widget.content = parsed(TextContent, content, "content").model_dump()
    elif widget.type == "chart":
        chosen, offered = parsed(ChartEdit, content, "content").chart_type, widget.content["allowed_chart_types"]
        if chosen not in offered:
            raise invalid([{"field": "content.chart_type", "message": f"Pick one of: {', '.join(offered)}."}])
        widget.content = widget.content | {"chart_type": chosen}
    elif widget.type == "image" and session is not None and user is not None:
        picture = parsed(ImageEdit, content, "content")
        if picture.image_id:
            own_image(session, user, picture.image_id)
        widget.content = picture.model_dump()
    else:
        raise invalid([{"field": "content", "message": "The numbers of this widget come from data. "
                                                       "Its title and its insight can be edited."}])


@router.get("/widgets/{id}/draft")
def read_widget(id: str, user: Caller, session: db.Db) -> Widget:
    return own_widget(session, user, id)[0]


@router.patch("/widgets/{id}/draft")
def save_edit(id: str, body: DraftEdit, user: Caller, session: db.Db) -> Widget:
    widget, report = own_widget(session, user, id)
    if report.status != "draft" or widget.state not in ("draft", "hidden"):
        raise Problem(409, "wrong-state", "The widget cannot be edited now",
                      f"The report is in status {report.status} and the widget in state {widget.state}. "
                      "A filled widget of a draft can be edited.")
    if body.row_version != widget.row_version:
        raise Problem(409, "stale-write", "The widget changed since it was loaded",
                      f"Row version {body.row_version} was sent and the stored version is {widget.row_version}. "
                      "Load the widget again and reapply the edit.", current_row_version=widget.row_version)
    change(widget, body.title, body.content, session, user)
    if body.state:
        widget.state = body.state
    if "insight" in body.model_fields_set:
        said = body.insight and body.insight.model_dump()["children"]
        widget.insight = {"children": said, "origin": "author"} if said else None
    widget.row_version += 1
    verifier.run(report)
    report.updated_at = db.now()
    session.commit()
    return widget


def editable(widget: db.Widget, report: db.Report) -> None:
    if report.status != "draft" or widget.state == "generating":
        raise Problem(409, "wrong-state", "The widget cannot be worked on now",
                      f"The report is in status {report.status} and the widget in state {widget.state}. "
                      "A widget of a draft can be worked on when no job runs on it.")


@router.post("/widgets/{id}/regenerate", status_code=202)
def regenerate(id: str, request: Request, user: Caller, session: db.Db) -> JobAccepted:
    """Builds one widget again from the source, whether it failed or is filled."""
    widget, report = own_widget(session, user, id)
    editable(widget, report)
    widget.state = "generating"
    return start_job(session, request, report, "generate", 1, "draft", widget)


@router.post("/widgets/{id}/assist", status_code=202)
def assist(id: str, body: Assist, request: Request, user: Caller, session: db.Db) -> JobAccepted:
    """Asks the AI model to change one widget. The job ends with a proposal on the widget."""
    widget, report = own_widget(session, user, id)
    editable(widget, report)
    if widget.type == "image" or widget.state != "draft" or widget.proposal:
        raise Problem(409, "wrong-state", "The widget cannot take a request now",
                      "The widget must be filled and on show, with no proposal waiting for an answer.")
    needs_model()
    widget.state = "generating"
    return start_job(session, request, report, "assist", 1, "draft", widget, body.instruction)


@router.get("/widgets/{id}/proposals")
def list_proposals(id: str, user: Caller, session: db.Db) -> list[Proposal]:
    """Every proposal made for the widget, newest first, whatever became of it."""
    return own_widget(session, user, id)[0].proposals[::-1]


@router.get("/reports/{id}/proposals")
def list_report_proposals(id: str, user: Caller, session: db.Db) -> list[Proposal]:
    """Every proposal made in the report, newest first. A widget removed for good takes its own with it."""
    report = own_report(session, user, id)
    return session.scalars(select(db.Proposal).where(db.Proposal.report_id == report.id)
                           .order_by(db.Proposal.created_at.desc(), db.Proposal.id.desc())).all()


def own_proposal(session, user, id: str) -> tuple[db.Proposal, db.Widget, db.Report]:
    proposal = session.get(db.Proposal, id)
    report = proposal and session.get(db.Report, proposal.report_id)
    if proposal is None or report.owner_id != user.id:
        raise Problem(404, "not-found", "Proposal not found", "No proposal has this ID.")
    if proposal.status != "pending":
        raise Problem(409, "wrong-state", "The proposal is already answered", f"It was {proposal.status}.")
    return proposal, session.get(db.Widget, proposal.widget_id), report


@router.post("/proposals/{id}/accept")
def accept(id: str, user: Caller, session: db.Db) -> Widget:
    """Puts what the proposal holds in place of the widget's own, and runs the check again."""
    proposal, widget, report = own_proposal(session, user, id)
    editable(widget, report)
    if proposal.based_on != widget.row_version:
        raise Problem(409, "stale-write", "The widget changed since the proposal was made",
                      "Reject the proposal and ask again.", current_row_version=widget.row_version)
    change(widget, proposal.title, proposal.content)
    if proposal.insight:
        widget.insight = proposal.insight
    widget.row_version += 1
    proposal.status, proposal.decided_at = "accepted", db.now()
    verifier.run(report)
    report.updated_at = db.now()
    session.commit()
    return widget


@router.post("/proposals/{id}/reject")
def reject(id: str, user: Caller, session: db.Db) -> Proposal:
    """Leaves the widget as it is. The proposal stays in the widget's history."""
    proposal, _, report = own_proposal(session, user, id)
    proposal.status, proposal.decided_at = "rejected", db.now()
    report.updated_at = db.now()
    session.commit()
    return proposal


@router.post("/widgets", status_code=201)
def add_widget(body: NewWidget, request: Request, user: Caller, session: db.Db) -> Created:
    """Adds a widget at the end of a page: an empty text to write in, or one that a job fills from the data."""
    page = session.get(db.Page, body.page_id)
    if page is None:
        raise Problem(404, "not-found", "Page not found", "No page has this ID.")
    report = own_report(session, user, page.report_id)
    if report.status != "draft":
        raise Problem(409, "wrong-state", "A widget cannot be added now",
                      f"The report is in status {report.status}. A widget is added to a draft.")
    if body.type == "image":
        # A picture is chosen by the author: it is ready at once, and no job and no indicator is needed.
        widget = plan.widget("image", body.title or "Image", body.width, None)
        widget.content = {"image_id": None, "alt": "", "fit": "contain"} | (body.content or {})
        widget.layout = body.layout and body.layout.model_dump(exclude_none=True)
        widget.position = len(page.widgets)
        page.widgets.append(widget)
        report.updated_at = db.now()
        session.commit()
        return {"widget": widget, "job_id": None}
    chosen = body.indicator.model_dump() if body.indicator else next(iter(report.intake["indicators"]), None)
    if body.by_hand and body.type != "narrative":
        raise invalid([{"field": "type", "message": "Only a text can be written by hand."}])
    # A text written by hand needs no indicator. Anything a job fills does.
    if chosen is None and not body.by_hand:
        raise invalid([{"field": "indicator", "message": "The report names no indicator. Send one with the widget."}])
    if body.instruction and not body.by_hand:
        needs_model()
    try:
        # Any indicator the source has can be shown, also one the request did not name.
        shown = plan.target(report.intake, chosen) if chosen else None
    except Failure as error:
        if error.code in ("indicator-not-found", "source-not-found"):
            raise invalid([{"field": "indicator", "message": error.message}])
        raise Problem(502, "source-unavailable", "The data source gave no answer", error.message)
    widget = plan.widget(body.type, body.title or (plan.title(body.type, shown) if shown else "Text"), body.width,
                         None if body.type == "narrative" else shown)
    widget.position = len(page.widgets)
    widget.layout = body.layout and body.layout.model_dump(exclude_none=True)
    page.widgets.append(widget)
    if body.by_hand:
        widget.state, widget.content, widget.verified = "draft", {"blocks": []}, {"n": 0, "m": 0}
        report.updated_at = db.now()
        session.commit()
        return {"widget": widget, "job_id": None}
    widget.state = "generating"
    return {"widget": widget, **start_job(session, request, report, "generate", 1, "draft", widget, body.instruction)}


@router.delete("/pages/{id}/widgets/{widget_id}", status_code=204)
def remove_widget(id: str, widget_id: str, user: Caller, session: db.Db) -> Response:
    """Takes a widget off its page for good. Hiding it, with a save of state hidden, keeps it."""
    widget, report = own_widget(session, user, widget_id)
    if widget.page_id != id:
        raise Problem(404, "not-found", "Widget not found", "The page has no widget with this ID.")
    editable(widget, report)
    # Kept, so that Undo (POST /pages/{id}/widgets/{widget_id}/restore) can put it back.
    session.add(db.DeletedWidget(id=widget.id, page_id=id, report_id=report.id, position=widget.position,
                                 data={column.name: getattr(widget, column.name) for column in db.Widget.__table__.columns
                                       if column.name not in ("id", "page_id", "position")}, deleted_at=db.now()))
    session.delete(widget)
    session.flush()
    session.expire(report)
    verifier.run(report)
    report.updated_at = db.now()
    session.commit()
    return Response(status_code=204)
