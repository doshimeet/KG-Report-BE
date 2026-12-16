"""The chat reply: the request is read from the conversation, the numbers come from Data360, and the words around them
come from a template. With no AI model, or one that may not receive what people type (model.private()), no model is called and
nothing the author typed or uploaded leaves this machine. With one that may, app/chat_model.py reads free wording and writes the
reply from the claims and the quotes: it never supplies a number, and the rules and templates answer when it fails."""
import logging
import threading

from sqlalchemy import select

from app import builders, chat_model, data360, data_query, db, documents, model, parse, usage, verifier
from app.errors import Failure, Problem
from app.settings import settings

log = logging.getLogger(__name__)
# Tests set it, so that the reply is made in the request and not in a thread.
INLINE = False
QUESTIONS = {
    "economies": "Which economies should I use? Name one or more countries or groups, for example Kenya or low income countries.",
    "indicators": "Which indicator would you like to see? For example GDP per capita, inflation or population.",
    "period": "Which years should the data cover?",
}
TITLES = {"chart": "{short}: bar chart", "kpi": "{short}: key figures", "table": "{short}: table"}


def new_widget(kind: str, title: str, content: dict, query_id: str, shown: dict,
               source_line: str = "", verified: dict | None = None) -> dict:
    return {"id": db.new_id("cw"), "type": kind, "title": title, "state": "draft",
            "width": "full" if kind == "chart" else "half", "row_version": 1,
            "content": content, "source_line": source_line, "verified": verified or {"n": 0, "m": 0},
            "failure": None, "insight": None, "query_id": query_id, "plan": shown}


def widgets_for(answer: dict, fields: dict) -> list[dict]:
    """A chart, the key figures and a table for each indicator of the request, made from the claims of the query."""
    with db.open_session() as session:
        rows = session.scalars(select(db.QueryClaim).where(db.QueryClaim.query_id == answer["query_id"])).all()
    claims = sorted((row.data for row in rows), key=lambda claim: (claim["economy"]["code"], claim["period"]))
    out = []
    for one in fields["indicators"]:
        made = [claim for claim in claims if claim["indicator"]["id"] == one["id"]]
        if not made:
            continue
        about = data360.metadata(one["database_id"], one["id"])["indicator_metadata"]
        shown = {"indicator": {"source": "data360", "database": one["database_id"], "id": one["id"], "name": one["name"]},
                 "economies": [economy["code"] for economy in fields["economies"]], "period": fields["period"]}
        short = builders.short(about)
        chart = builders.chart(about, made) | {"chart_type": "bar"}
        known = {claim["id"]: claim for claim in made}
        source = builders.source_line(made)
        for kind, content in (("chart", chart), ("kpi", builders.kpi(about, made)), ("table", builders.table(about, made))):
            # The same check the canvas gets, so a number in a reply is marked verified when it matches its claim.
            content, count = verifier.check(content, known)
            out.append(new_widget(kind, TITLES[kind].format(short=short), content, answer["query_id"], shown, source, count))
    return out


def sentence(fields: dict, answer: dict, count: int, limited: bool, unresolved: list[dict]) -> str:
    names = ", ".join(one["name"] for one in fields["indicators"])
    where = " and ".join(economy["name"] for economy in fields["economies"])
    period = fields["period"]
    text = f"Here is the data you asked for: {names} in {where}, {period['from']} to {period['to']}, shown in {count} widgets."
    if limited:
        text += f" Data are available only for {period['from']} to {period['to']}, so the period was adjusted."
    if answer["missing"]:
        text += " Some years have no value and are left out: " + "; ".join(
            f"{gap['economy']} {', '.join(map(str, gap['years']))}" for gap in answer["missing"]) + "."
    if unresolved:
        text += " I could not find " + ", ".join(f"'{one['name']}'" for one in unresolved) + ", so it is left out."
    return text


def may_use_model(session, owner: str) -> bool:
    """The chat uses the AI model when one is set up that may receive what people type, AI work is not stopped and the person has
    allowance left. Otherwise the rules and the templates answer, as they always did."""
    if not (model.on() and model.private()):
        return False
    try:
        usage.allow(session, owner)
    except Problem:
        return False
    return True


def by_model(question: str, query_id: str | None, quotes: list[dict], ledger: list, body: dict) -> str | None:
    """The reply in the model's words, from the claims of the query and the quotes. None when the model does not keep the rules:
    the template then writes."""
    try:
        text, body["answer"] = chat_model.explain(question, chat_model.facts(query_id) if query_id else [], quotes, ledger)
        return text
    except Failure as error:
        log.warning("the template writes the reply: %s", error.message)
        return None


def make(chat_id: str, message_id: str) -> None:
    """Writes the reply of one assistant message. Runs in a thread, so it opens its own session."""
    ledger, owner, report_id = [], None, chat_id
    try:
        with db.open_session() as session:
            chat = session.get(db.Chat, chat_id)
            history = [{"role": row.role, "text": row.text} for row in chat.messages if not row.cleared and row.id != message_id
                       and row.status != "failed"]
            document = session.get(db.Document, chat.document_id) if chat.document_id else None
            report = session.get(db.Report, chat.report_id) if chat.report_id else None
            context = report and {"economies": report.intake["economies"], "period": report.intake["period"]}
            owner, report_id = chat.owner_id, chat.report_id or chat_id
            smart = may_use_model(session, owner)
        said = None
        if smart:
            try:
                said = chat_model.understand(history, context, ledger)
            except Failure as error:
                log.warning("chat %s: the rules read the request: %s", chat_id, error.message)
        if said and said["kind"] == "other":
            finish(chat_id, message_id, "done", said["reply"], {"request": None, "quotes": []}, "assistant", settings.model_name)
            return
        result = parse.parse([{"role": "user", "text": said["request"]}] if said else history, context)
        body = {"request": result["fields"]}
        quotes = documents.search([document], history[-1]["text"], 2) if document and document.status == "ready" else []
        agent, by = "document-synthesis" if quotes else "data-assistant", None
        if not result["complete"]:
            body["question"] = result["question"]
            if quotes:
                text, body["question"] = "Here is what the document says about it.", None
                if smart and (spoken := by_model(history[-1]["text"], None, quotes, ledger, body)):
                    text, by = spoken, settings.model_name
            else:
                text = QUESTIONS[result["question"]["topic"]]
        else:
            fields = result["fields"]
            answer = data_query.query(owner, {
                "indicators": [{"database_id": one["database_id"], "indicator_id": one["id"]} for one in fields["indicators"]],
                "economies": [economy["code"] for economy in fields["economies"]], "period": fields["period"]})
            widgets = widgets_for(answer, fields)
            if widgets:
                body["widgets"], text = widgets, sentence(fields, answer, len(widgets), result["limited"], result["unresolved"])
                if smart and (spoken := by_model(history[-1]["text"], answer["query_id"], quotes, ledger, body)):
                    text, by = spoken, settings.model_name
            else:
                text = ("There is no existing data for " + ", ".join(one["name"] for one in fields["indicators"]) +
                        f" in {' and '.join(e['name'] for e in fields['economies'])}, {fields['period']['from']} to {fields['period']['to']}.")
        body["quotes"] = quotes
        finish(chat_id, message_id, "done", text, body, agent, by)
    except Failure as error:
        log.warning("chat %s: %s", chat_id, error.message)
        finish(chat_id, message_id, "failed", "The data source gave no answer. Try again.", {"error": {"code": "data_source_unavailable"}})
    except Exception:
        log.exception("chat %s: the reply failed", chat_id)
        finish(chat_id, message_id, "failed", "The reply failed. Try again.", {"error": {"code": "internal"}})
    finally:
        if owner and ledger:
            chat_model.record(owner, report_id, message_id, ledger)


def finish(chat_id: str, message_id: str, status: str, text: str, body: dict, agent: str | None = None,
           used: str | None = None) -> None:
    with db.open_session() as session:
        row = session.get(db.Message, message_id)
        # A reply the author stopped stays stopped.
        if row is None or row.status != "streaming":
            return
        row.status, row.text, row.body = status, text, {**body, "agent": agent, "model": used or ("rules" if agent else None)}
        chat = session.get(db.Chat, chat_id)
        chat.updated_at = db.now()
        session.commit()


def start(chat_id: str, message_id: str) -> None:
    if INLINE:
        make(chat_id, message_id)
    else:
        threading.Thread(target=make, args=(chat_id, message_id), daemon=True).start()


def intake_from(request: dict, title: str, catalog_persona) -> dict:
    """The intake of a report made from a chat's request."""
    return {"request": title[:2000] or "From a chat", "report_type": "scratch",
            "persona": {"id": catalog_persona.id, "version": catalog_persona.version}, "audience": catalog_persona.audience,
            "tone": catalog_persona.tone, "length": catalog_persona.length,
            "economies": [economy["code"] for economy in request["economies"]],
            "indicators": [{"source": "data360", "database": one["database_id"], "id": one["id"]} for one in request["indicators"]],
            "period": request["period"], "sources": [], "external_publishing": False, "pages": None}

