"""The chat reply: the request is read from the conversation, the numbers come from Data360, and the words around them are
checked against the numbers.

With an AI model set up, the model reads what is asked and writes the text. Without one, plain code reads the words and a
template writes. Either way the values are Data360's, fetched for the reply, and each figure names the row it came from.
"""
import logging
import threading

from sqlalchemy import select

from app import builders, changes, chat_model, data360, data_query, db, documents, model, parse, periods, steps, usage, verifier, writer
from app.errors import Failure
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
    first, last = periods.ends(fields["period"])
    text = f"Here is the data you asked for: {names} in {where}, {first} to {last}, shown in {count} widgets."
    if limited:
        text += f" Data are available only for {first} to {last}, so the period was adjusted."
    if periods.months(fields["period"]) and answer["series"] and not any("-" in point["period"] for one in answer["series"] for point in one["points"]):
        text += " The source has yearly values only, so the values are for whole years."
    if answer["missing"]:
        text += " Some years have no value and are left out: " + "; ".join(
            f"{gap['economy']} {', '.join(map(str, gap['years']))}" for gap in answer["missing"]) + "."
    if unresolved:
        text += " I could not find " + ", ".join(f"'{one['name']}'" for one in unresolved) + ", so it is left out."
    return text


# With more series than this the words would repeat what the widgets show.
MOST_TOLD = 3


def findings(answer: dict, asked: str, with_model: bool) -> tuple[str, bool]:
    """What the values say, in words, and whether the model wrote it. Every value in it is that of its claim."""
    with db.open_session() as session:
        made = writer.in_order([row.data for row in session.scalars(select(db.QueryClaim).where(db.QueryClaim.query_id == answer["query_id"]))])
    if not made:
        return "", False
    plain = lambda pieces: "".join(piece.get("text") or piece["display"] for piece in pieces)
    if with_model:
        try:
            with steps.step("write", by="model", count=len(made)):
                return "\n\n".join(plain(pieces) for pieces in writer.by_model("text", made, None, asked[:500])[1]), True
        except Failure as error:
            log.warning("the template writes the reply: %s", error.message)
    groups: dict[tuple, list[dict]] = {}
    for claim in made:
        groups.setdefault(writer.subject(claim), []).append(claim)
    if len(groups) > MOST_TOLD:
        return "", False
    with steps.step("write", by="rules", count=len(made)):
        return "\n\n".join(plain(writer.paragraph(series)["children"]) for series in groups.values()), False


def asked_for(history: list[dict], beside_report: bool) -> list[dict]:
    """The messages a data request is read from. Beside a report, those that only changed it say nothing about data, and a
    message that names an indicator of its own starts a new request."""
    if not beside_report:
        return history
    history = [line for line in history if not line.get("handled")]
    since = [at for at, line in enumerate(history) if line.get("answered")]
    fresh = history[since[-1] + 1:] if since else history
    if fresh and parse.read([line["text"] for line in fresh if line["role"] == "user"], None)["topics"]:
        return fresh
    return history


def answer(history: list[dict], context: dict | None, report: db.Report | None, document, owner: str, with_model: bool) -> tuple[str, dict, str, bool]:
    """The reply to the last message: its text, its parts, who answers, and whether the model had a hand in it."""
    said, by_model = history[-1]["text"], False
    proposal, request = None, None
    if with_model:
        try:
            with steps.step("understand", by="model"):
                read = changes.by_model(history, report)
            by_model = bool(read)
            proposal, request = read if read.get("changes") or read.get("text") else None, read.get("request")
        except Failure as error:
            log.warning("plain code reads the message: %s", error.message)
    if report and not by_model:
        with steps.step("understand", by="rules"):
            proposal = changes.by_rules(said, report)
    if proposal:
        made = proposal.get("changes") or []
        return (proposal.get("text") or changes.sentence(made), {"changes": made, "suggestions": proposal.get("suggestions") or [], "handled": True},
                "report-assistant" if made else "assistant", by_model)
    result = parse.parse([{"role": "user", "text": request}] if request else asked_for(history, report is not None), context)
    body = {"request": result["fields"]}
    quotes = documents.search([document], said, 2) if document and document.status == "ready" else []
    body["quotes"], agent = quotes, "document-synthesis" if quotes else "data-assistant"
    if not result["complete"]:
        topic = result["question"]["topic"]
        if quotes:
            if with_model:
                try:
                    with steps.step("write", by="model", count=len(quotes)):
                        return chat_model.explain(said, [], quotes, None)[0], body, agent, True
                except Failure as error:
                    log.warning("the template writes the reply: %s", error.message)
            return "Here is what the document says about it.", body, agent, by_model
        if report and topic == "indicators":
            return ("Describe what to change in this report, or name an indicator to add. For example:",
                    body | {"suggestions": changes.suggestions(report), "handled": True}, "report-assistant", by_model)
        return QUESTIONS[topic], body | {"question": result["question"]}, agent, by_model
    fields = result["fields"]
    found = data_query.query(owner, {
        "indicators": [{"database_id": one["database_id"], "indicator_id": one["id"]} for one in fields["indicators"]],
        "economies": [economy["code"] for economy in fields["economies"]], "period": fields["period"]})
    with steps.step("build", by="rules") as step:
        widgets = widgets_for(found, fields)
        step["count"] = len(widgets)
    if not widgets:
        return ("There is no existing data for " + ", ".join(one["name"] for one in fields["indicators"]) +
                f" in {' and '.join(e['name'] for e in fields['economies'])}, {periods.span(fields['period'])}."), body, agent, by_model
    told, wrote = findings(found, said, with_model)
    text = sentence(fields, found, len(widgets), result["limited"], result["unresolved"])
    return "\n\n".join(filter(None, [text, told])), body | {"widgets": widgets}, agent, by_model or wrote


def keep_steps(message_id: str, rows: list[dict]) -> None:
    """Stores the steps of a reply while it is made, so that the chat shows them."""
    with db.open_session() as session:
        row = session.get(db.Message, message_id)
        if row and row.status == "streaming":
            row.body = {**(row.body or {}), "steps": rows}
            session.commit()


def make(chat_id: str, message_id: str) -> None:
    """Writes the reply of one assistant message. Runs in a thread, so it opens its own session."""
    try:
        with db.open_session() as session:
            chat = session.get(db.Chat, chat_id)
            history = lines_of(chat, message_id)
            document = session.get(db.Document, chat.document_id) if chat.document_id else None
            report = session.get(db.Report, chat.report_id) if chat.report_id else None
            context = report and {"economies": report.intake["economies"], "period": report.intake["period"]}
            owner, with_model = chat.owner_id, usage.ready(session, chat.owner_id)
            with usage.charged(owner, "chat", chat.report_id), steps.watch(lambda rows: keep_steps(message_id, rows)):
                text, body, agent, by_model = answer(history, context, report, document, owner, with_model)
        finish(chat_id, message_id, "done", text, body, agent, settings.model_name if by_model else "rules")
    except Failure as error:
        log.warning("chat %s: %s", chat_id, error.message)
        finish(chat_id, message_id, "failed", "The data source gave no answer. Try again.", {"error": {"code": "data_source_unavailable"}})
    except Exception:
        log.exception("chat %s: the reply failed", chat_id)
        finish(chat_id, message_id, "failed", "The reply failed. Try again.", {"error": {"code": "internal"}})


def lines_of(chat: db.Chat, but: str) -> list[dict]:
    """The conversation so far. handled marks a message that changed the report, and its reply; answered a reply with data."""
    rows = [row for row in chat.messages if not row.cleared and row.id != but and row.status != "failed"]
    lines = []
    for at, row in enumerate(rows):
        reply = row if row.role == "assistant" else rows[at + 1] if at + 1 < len(rows) and rows[at + 1].role == "assistant" else None
        body = (reply and reply.body) or {}
        lines.append({"role": row.role, "text": row.text, "handled": bool(body.get("handled")),
                      "answered": row.role == "assistant" and bool(body.get("widgets"))})
    return lines


def finish(chat_id: str, message_id: str, status: str, text: str, body: dict, agent: str | None = None, by: str = "rules") -> None:
    with db.open_session() as session:
        row = session.get(db.Message, message_id)
        # A reply the author stopped stays stopped.
        if row is None or row.status != "streaming":
            return
        done = (row.body or {}).get("steps") or []
        row.status, row.text, row.body = status, text, {**body, "steps": done, "agent": agent, "model": by if agent else None}
        chat = session.get(db.Chat, chat_id)
        chat.updated_at = db.now()
        session.commit()


def introduce(chat: db.Chat, report: db.Report, done: list[dict]) -> None:
    """Starts the chat of a new report with what is known of it: the request, and what was made from it."""
    now, shown = db.now(), [widget for page in report.pages for widget in page.widgets if widget.state != "hidden"]
    ready, failed = [w for w in shown if w.state == "draft"], [w for w in shown if w.state == "failed"]
    claims_ = [row.data for row in report.claim_rows]
    names = {claim["economy"]["code"]: claim["economy"]["name"] for claim in claims_}
    about = list(dict.fromkeys(builders.short(claim["indicator"]) for claim in claims_))
    count = lambda n, word: f"{n} {word}{'' if n == 1 else 's'}"
    text = f"Your report is ready: {count(len(ready), 'widget')} on {count(len(report.pages), 'page')}, built from {count(len(claims_), 'value')} of Data360."
    if about:
        places = [names.get(code, code) for code in report.intake["economies"]]
        where = ", ".join(places[:6]) + (f" and {len(places) - 6} more" if len(places) > 6 else "")
        text += f"\n\nIt covers **{', '.join(about)}** in **{where}**, {periods.span(report.intake['period'])}."
    if failed:
        text += f"\n\n{count(len(failed), 'widget')} could not be filled: " + ", ".join(w.title for w in failed) + "."
    text += "\n\nDescribe what to change, or name another indicator to add."
    chat.title = report.title[:200]
    chat.messages = [
        db.Message(id=db.new_id("msg"), number=1, role="user", at=now, text=report.intake["request"], status=None, body={"handled": True}),
        db.Message(id=db.new_id("msg"), number=2, role="assistant", at=now, text=text, status="done", body={
            "handled": True, "agent": "report-assistant", "model": "rules", "steps": done, "suggestions": changes.suggestions(report)})]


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

