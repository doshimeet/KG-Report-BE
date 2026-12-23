"""The request: read what the author typed, edit the request of a report, and plan the pages."""
from fastapi import APIRouter, Request

from app import correct, db, form_suggest, form_widgets, parse, usage
from app.api.reports import not_in_the_catalog, own_report, start_job
from app.auth import Caller
from app.errors import Problem, invalid
from app.schemas import CorrectRequest, CorrectReply, Intake, JobAccepted, ParseReply, ParseRequest, Report, RequestEdit, SuggestionsReply, SuggestionsRequest, WidgetsReply, WidgetsRequest

router = APIRouter()


@router.post("/requests/parse")
def parse_request(body: ParseRequest, user: Caller) -> ParseReply:
    """Turns the conversation so far into the fields of a request, or says what is still missing.

    It asks for the economies first, then the indicators, then the years. A name that matches nothing is listed as unresolved
    and never guessed. The words are matched against Data360's own lists, and no AI model reads them.
    """
    return parse.parse([message.model_dump() for message in body.messages], body.context and body.context.model_dump(by_alias=True))


@router.post("/requests/correct")
def correct_texts(body: CorrectRequest, user: Caller, session: db.Db) -> CorrectReply:
    """Has the AI model correct the spelling of what was typed into the text boxes of a request.

    available is false when no model is set up, AI work is stopped, the allowance is used up or the model gave no answer.
    The texts then come back as they were sent, and the author goes on with them. on_topic is false when the text named request
    asks for something other than a data report, and null when nothing was judged.
    report_type is the type that suits the request, or null.
    """
    texts = {key: text for key, text in body.texts.items() if text.strip()}
    made = None
    if texts and usage.ready(session, user.id):
        with usage.charged(user.id, "correct"):
            made = correct.correct(texts)
    corrected, on_topic, report_type = made or ({}, None, None)
    return {"available": made is not None, "texts": {**body.texts, **corrected}, "on_topic": on_topic, "report_type": report_type}


@router.post("/requests/widgets")
def change_widgets(body: WidgetsRequest, user: Caller, session: db.Db) -> WidgetsReply:
    """Changes the widgets and the scope of a request as the author asks in words. For the Widgets step of the guided form.

    The answers of the form are sent as they are and come back changed, with what was done in text. Nothing is stored. The AI model
    reads the words when it can be used (available is true then). Plain code reads the common requests otherwise.
    """
    before = body.model_dump(by_alias=True, exclude={"text", "request"})
    if before["period"]:
        before["period"] = {key: value for key, value in before["period"].items() if value is not None}
    for widget in before["widgets"]:
        widget["elements"] = [{key: value for key, value in element.items() if value is not None or key == "indicator"} for element in widget["elements"]]
    with usage.charged(user.id, "form"):
        return form_widgets.change(body.text, body.request, before, usage.ready(session, user.id))


@router.post("/requests/suggestions")
def suggest_widgets(body: SuggestionsRequest, user: Caller, session: db.Db) -> SuggestionsReply:
    """Suggests widgets for a request from what it asks and how much data each indicator has. For the Widgets step of the guided form.

    Each is of one theme: figures with tables, several texts, or a map with its values. available is false when the AI model cannot be
    used or gave no usable answer. Nothing is stored.
    """
    made = None
    if usage.ready(session, user.id):
        with usage.charged(user.id, "form"):
            made = form_suggest.suggest(body.model_dump(by_alias=True, exclude_none=True) | {"period": body.period and body.period.model_dump(by_alias=True, exclude_none=True)})
    return {"available": made is not None, "widgets": made or []}


@router.patch("/reports/{id}/request")
def edit_request(id: str, body: RequestEdit, user: Caller, session: db.Db) -> Report:
    """Changes any part of the request of a report, or puts the defaults back (clear: true). The widgets stay as they are."""
    report = own_report(session, user, id)
    if report.status == "finalised":
        raise Problem(409, "wrong-state", "The request cannot be changed now", "A finalised report is not edited.")
    if body.row_version is not None and body.row_version != report.row_version:
        raise Problem(409, "stale-write", "The report changed since it was loaded",
                      f"Row version {body.row_version} was sent and the stored version is {report.row_version}. "
                      "Load the report again and reapply the edit.", current_row_version=report.row_version)
    if body.clear:
        changed = {"request": "Describe your report", "economies": [], "indicators": [], "sources": [], "pages": None,
                   "external_publishing": False}
    else:
        changed = {key: value for key, value in body.model_dump(exclude_unset=True, by_alias=True).items() if key not in ("row_version", "clear")}
    merged = {**report.intake, **changed}
    try:
        # A cleared request has no economy, which a report must name: it is stored as the author left it.
        intake = Intake.model_validate(merged) if not body.clear else None
    except Exception as error:
        raise invalid([{"field": ".".join(["intake", *map(str, e["loc"])]), "message": e["msg"]}
                       for e in getattr(error, "errors", lambda: [{"loc": [], "msg": str(error)}])()])
    if intake and (errors := not_in_the_catalog(intake)):
        raise invalid(errors)
    report.intake = intake.model_dump(by_alias=True) if intake else merged
    report.updated_at = db.now()
    session.commit()
    return report


@router.post("/reports/{id}/plan", status_code=202)
def plan_report(id: str, request: Request, user: Caller, session: db.Db) -> JobAccepted:
    """Proposes the pages and the widgets of the report from its request. The same as POST /reports/{id}/outline.

    The widgets arrive planned, with no data yet: read the report once the job has finished.
    """
    report = own_report(session, user, id)
    if report.status not in ("intake", "outline"):
        raise Problem(409, "wrong-state", "The report cannot be planned now",
                      f"The report is in status {report.status}. Planning starts from intake or outline.")
    return start_job(session, request, report, "plan", 1, "planning")
