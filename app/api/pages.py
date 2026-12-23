"""Pages: add one, and save the layout of one. A layout change touches no widget's content and no version."""
from fastapi import APIRouter

from app import db
from app.api.reports import own_report
from app.auth import Caller
from app.errors import Problem, invalid
from app.schemas import LayoutEdit, NewPage, Page

router = APIRouter()


def open_for_layout(report: db.Report) -> None:
    if report.status not in ("outline", "draft"):
        raise Problem(409, "wrong-state", "The layout cannot be changed now",
                      f"The report is in status {report.status}. Pages are laid out in an outline or a draft.")


@router.post("/reports/{id}/pages", status_code=201)
def add_page(id: str, body: NewPage, user: Caller, session: db.Db) -> Page:
    """Adds an empty page before the page named in before, or after the last one."""
    report = own_report(session, user, id)
    open_for_layout(report)
    at = next((number for number, page in enumerate(report.pages) if page.id == body.before), len(report.pages))
    if body.before and at == len(report.pages):
        raise invalid([{"field": "before", "message": "This page is not in the report."}])
    page = db.Page(id=db.new_id("pg"), position=at, title=body.title, columns=body.columns, widgets=[])
    report.pages.insert(at, page)
    for position, one in enumerate(report.pages):
        one.position = position
    report.updated_at = db.now()
    session.commit()
    return page


@router.patch("/pages/{id}/layout")
def save_layout(id: str, body: LayoutEdit, user: Caller, session: db.Db) -> Page:
    """Saves the title and the columns of a page, and the order and the widths of its widgets.

    widgets is the whole page in its new order. A widget of another page of the report moves to this one.
    """
    page = session.get(db.Page, id)
    if page is None:
        raise Problem(404, "not-found", "Page not found", "No page has this ID.")
    report = own_report(session, user, page.report_id)
    open_for_layout(report)
    if body.title:
        page.title = body.title
    if body.columns:
        page.columns = body.columns
    if body.widgets is not None:
        home = {widget.id: (widget, other) for other in report.pages for widget in other.widgets}
        sent = [placed.id for placed in body.widgets]
        errors = [{"field": f"widgets.{at}.id", "message": "This widget is not in the report." if id not in home
                   else "This widget is in the request twice."}
                  for at, id in enumerate(sent) if id not in home or id in sent[:at]]
        if left_out := [widget.id for widget in page.widgets if widget.id not in sent]:
            # Nothing is deleted by leaving it out. Removing a widget has its own call.
            errors.append({"field": "widgets", "message": f"The page also holds {', '.join(left_out)}. "
                                                          "Send every widget of the page."})
        if errors:
            raise invalid(errors)
        for placed in body.widgets:
            widget, other = home[placed.id]
            if other is not page:
                other.widgets.remove(widget)
                for position, stays in enumerate(other.widgets):
                    stays.position = position
            widget.width = placed.width or widget.width
        page.widgets = [home[id][0] for id in sent]
        for position, widget in enumerate(page.widgets):
            widget.position = position
    report.updated_at = db.now()
    session.commit()
    return page
