"""Widgets: read one, and save what the author changed by hand. Every save runs the check again."""
from fastapi import APIRouter
from pydantic import ValidationError

from app import db, verifier
from app.auth import Caller
from app.errors import Problem, invalid
from app.schemas import ChartEdit, DraftEdit, TextContent, Widget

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


def change(widget: db.Widget, title: str | None, content: dict | None) -> None:
    """Puts a new title or new content on a widget. What the author may change depends on the type."""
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
    change(widget, body.title, body.content)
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
