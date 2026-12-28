"""Chats: a conversation that asks for data, with the replies as messages that may stream, and the widgets of a reply added to a report."""
import json
import time

from fastapi import APIRouter, Request, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from app import builders, catalog, chat, db, ids, structure, verifier
from app.api.documents import own_document
from app.api.reports import lay_out, own_report
from app.auth import Caller
from app.errors import Problem, invalid
from app.schemas import Report
from app.schemas_chat import (ChatEdit, ChatOut, ChatPage, FromChat, FromChatReply, MessageAccepted, MessageOut, NewChat,
                              NewMessage)

router = APIRouter()
PAGE = 30
PAUSE, QUIET, LONGEST = 0.3, 15, 200


def own_chat(session, user, id: str, deleted: bool = False) -> db.Chat:
    row = session.get(db.Chat, id)
    if row is None or row.owner_id != user.id or bool(row.deleted_at) != deleted:
        raise Problem(404, "not-found", "Chat not found", "No chat has this ID.")
    return row


def out(row: db.Message) -> dict:
    body = row.body or {}
    return {"id": row.id, "role": row.role, "at": row.at, "text": row.text, "status": row.status, "agent": body.get("agent"),
            "model": body.get("model"), "model_note": body.get("model_note"), "quotes": body.get("quotes") or [], "question": body.get("question"),
            "request": body.get("request"), "widgets": [ids.identified(widget) for widget in body.get("widgets") or []], "added": body.get("added") or {},
            "error": body.get("error"), "steps": [ids.typed(step) for step in body.get("steps") or []], "changes": body.get("changes") or [],
            "suggestions": body.get("suggestions") or [], "closing": body.get("closing")}


@router.get("/chats")
def list_chats(user: Caller, session: db.Db, archived: bool = False, cursor: str | None = None) -> ChatPage:
    """The chats of the caller, newest first. archived=true lists the archived ones."""
    rows = session.scalars(select(db.Chat).where(db.Chat.owner_id == user.id, db.Chat.deleted_at.is_(None),
                                                  db.Chat.archived == archived)
                           .order_by(db.Chat.updated_at.desc(), db.Chat.id)).all()
    start = int(cursor) if cursor and cursor.isdigit() else 0
    shown = rows[start:start + PAGE]
    return {"items": shown, "next_cursor": str(start + PAGE) if len(rows) > start + PAGE else None}


@router.post("/chats", status_code=201)
def create_chat(body: NewChat, user: Caller, session: db.Db) -> ChatOut:
    """A new chat. It has no title until the first message, which gives it one.

    introduce: true starts it with the request of its report and what was made from it, ready for changes."""
    report = own_report(session, user, body.report_id) if body.report_id else None
    if body.document_id:
        own_document(session, user, body.document_id)
    now = db.now()
    row = db.Chat(id=db.new_id("cht"), owner_id=user.id, title="", archived=False, report_id=body.report_id,
                  document_id=body.document_id, created_at=now, updated_at=now)
    if report and body.introduce:
        # What the newest job of the report did, to show how it was made.
        job = session.scalars(select(db.Job).where(db.Job.report_id == report.id, db.Job.type == "generate")
                              .order_by(db.Job.created_at.desc()).limit(1)).first()
        chat.introduce(row, report, job.steps if job else [])
    session.add(row)
    session.commit()
    return row


@router.patch("/chats/{id}")
def edit_chat(id: str, body: ChatEdit, user: Caller, session: db.Db) -> ChatOut:
    """Renames, archives or restores a chat, or gives it a document."""
    row = own_chat(session, user, id)
    if body.title is not None:
        row.title = body.title
    if body.archived is not None:
        row.archived = body.archived
    if "document_id" in body.model_fields_set:
        if body.document_id:
            own_document(session, user, body.document_id)
        row.document_id = body.document_id
    session.commit()
    return row


@router.delete("/chats/{id}", status_code=204)
def delete_chat(id: str, user: Caller, session: db.Db):
    """Takes the chat off the list. It is kept, so that POST /chats/{id}/restore can bring it back (Undo)."""
    own_chat(session, user, id).deleted_at = db.now()
    session.commit()


@router.post("/chats/{id}/restore")
def restore_chat(id: str, user: Caller, session: db.Db) -> ChatOut:
    row = own_chat(session, user, id, deleted=True)
    row.deleted_at = None
    session.commit()
    return row


@router.get("/chats/{id}/messages")
def list_messages(id: str, user: Caller, session: db.Db) -> list[MessageOut]:
    return [out(row) for row in own_chat(session, user, id).messages if not row.cleared]


@router.delete("/chats/{id}/messages", status_code=204)
def clear_messages(id: str, user: Caller, session: db.Db):
    """Clears the chat and keeps it in the list. The messages cannot be brought back."""
    row = own_chat(session, user, id)
    for message in row.messages:
        message.cleared = True
    session.commit()


@router.post("/chats/{id}/messages", status_code=202)
def send_message(id: str, body: NewMessage, user: Caller, session: db.Db) -> MessageAccepted:
    """Sends a message. The reply is made at once and read from GET /chats/{id}/messages/{message_id}/events as it grows."""
    row = own_chat(session, user, id)
    if row.document_id != body.document_id and body.document_id:
        own_document(session, user, body.document_id)
        row.document_id = body.document_id
    now, number = db.now(), len(row.messages) + 1
    if not row.title:
        row.title = body.text[:80]
    row.messages.append(db.Message(id=db.new_id("msg"), number=number, role="user", at=now, text=body.text, status=None, body=None))
    reply = db.Message(id=db.new_id("msg"), number=number + 1, role="assistant", at=now, text="", status="streaming", body={})
    row.messages.append(reply)
    row.updated_at = now
    session.commit()
    chat.start(row.id, reply.id)
    return {"message_id": reply.id}


def own_message(session, user, chat_id: str, message_id: str) -> db.Message:
    row = own_chat(session, user, chat_id)
    message = session.get(db.Message, message_id)
    if message is None or message.chat_id != row.id or message.cleared:
        raise Problem(404, "not-found", "Message not found", "The chat has no message with this ID.")
    return message


def event(name: str, data) -> str:
    return f"event: {name}\ndata: {json.dumps(data, default=str, ensure_ascii=False)}\n\n"


def stream(chat_id: str, message_id: str):
    """The events of one reply: the steps while it is made, then tokens, then the question, the quotes and the widgets, then the whole message."""
    opened = spoke = time.monotonic()
    told = []
    while time.monotonic() - opened < LONGEST:
        with db.open_session() as session:
            message = session.get(db.Message, message_id)
            status, shown = message.status, out(message) if message.status != "streaming" else None
            doing = [ids.typed(step) for step in (message.body or {}).get("steps") or []]
        if status != "streaming":
            break
        if doing != told:
            yield event("steps", doing)
            told, spoke = doing, time.monotonic()
        if time.monotonic() - spoke >= QUIET:
            yield ": waiting\n\n"
            spoke = time.monotonic()
        time.sleep(PAUSE)
    else:
        yield event("error", {"code": "timeout"})
        return
    if status == "failed":
        yield event("error", shown["error"] or {"code": "internal"})
        return
    words = shown["text"].split(" ")
    for at in range(0, len(words), 3):
        yield event("token", {"text": " ".join(words[at:at + 3]) + (" " if at + 3 < len(words) else "")})
    if shown["question"]:
        yield event("question", shown["question"])
    if shown["quotes"]:
        yield event("quotes", shown["quotes"])
    if shown["widgets"]:
        yield event("widgets", shown["widgets"])
    yield event("done", MessageOut.model_validate(shown).model_dump(mode="json"))


@router.get("/chats/{id}/messages/{message_id}/events", response_class=StreamingResponse)
def reply_events(id: str, message_id: str, user: Caller, session: db.Db):
    """The reply as server-sent events: steps (all so far, each time one starts or ends), token, question, quotes, widgets, done (the whole message) or error."""
    own_message(session, user, id, message_id)
    return StreamingResponse(stream(id, message_id), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/chats/{id}/messages/{message_id}/stop")
def stop_reply(id: str, message_id: str, user: Caller, session: db.Db) -> MessageOut:
    """Ends a reply that is still being made. The message is kept as it is, with status stopped."""
    message = own_message(session, user, id, message_id)
    if message.status == "streaming":
        message.status = "stopped"
        session.commit()
    return out(message)


@router.get("/chats/{id}/export", response_class=Response)
def export_chat(id: str, user: Caller, session: db.Db, format: str = "md") -> Response:
    """The chat as a file: md (text/markdown) or txt (text/plain)."""
    if format not in ("md", "txt"):
        raise invalid([{"field": "format", "message": "Pick md or txt."}])
    row = own_chat(session, user, id)
    lines = []
    for message in row.messages:
        if message.cleared:
            continue
        who = "You" if message.role == "user" else "Atlas"
        lines.append(f"**{who}:** {message.text}" if format == "md" else f"{who}: {message.text}")
    title = row.title or "Chat"
    text = (f"# {title}\n\n" if format == "md" else f"{title}\n\n") + "\n\n".join(lines) + "\n"
    kind = "text/markdown" if format == "md" else "text/plain"
    return Response(text, media_type=f"{kind}; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{title[:60].replace(chr(34), "")}.{format}"'})


@router.post("/reports/{id}/widgets/from-chat", status_code=201)
def add_from_chat(id: str, body: FromChat, request: Request, user: Caller, session: db.Db) -> FromChatReply:
    """Adds widgets of a chat reply to a report (the Add to report button). id is new to make a report from the chat's request.

    Nothing is fetched again: the claims of the numbers go with the widgets.
    """
    message = own_message(session, user, body.chat_id, body.message_id)
    shown = out(message)
    chosen = [widget for widget in shown["widgets"] if widget["id"] in body.widget_ids]
    if len(chosen) != len(set(body.widget_ids)):
        raise invalid([{"field": "widget_ids", "message": "Some of these widgets are not in the message."}])
    now = db.now()
    if id == "new":
        persona = catalog.PERSONAS[0]
        title = own_chat(session, user, body.chat_id).title or "From a chat"
        report = db.Report(id=db.new_id("rep"), owner_id=user.id, owner_name=user.name, title=title[:200], status="draft",
                           created_at=now, updated_at=now, intake=chat.intake_from(shown["request"], title, persona), pages=[])
        session.add(report)
    else:
        report = own_report(session, user, id)
        if report.status != "draft":
            raise Problem(409, "wrong-state", "A widget cannot be added now",
                          f"The report is in status {report.status}. Widgets are added to a draft.")
    page = next((page for page in report.pages if page.id == body.page_id), None) if body.page_id else \
        structure.body_page(report)
    if body.page_id and page is None:
        raise Problem(404, "not-found", "Page not found", "The report has no page with this ID.")
    if page is None:
        page = db.Page(id=db.new_id("pg"), position=len(report.pages), title="From the chat", columns=2, widgets=[])
        report.pages.append(page)
    session.flush()
    known = {claim.data["fingerprint"]: claim.id for claim in report.claim_rows}
    wanted = {id for widget in chosen for id in claim_ids(widget["content"])}
    stored = {row.id: row.data for row in session.scalars(select(db.QueryClaim).where(db.QueryClaim.id.in_(wanted)))}
    remap = {}
    for old, data in stored.items():
        if data["fingerprint"] in known:
            remap[old] = known[data["fingerprint"]]
            continue
        # A claim ID is the key of the claims table: the same claim in a second report gets an ID of its own.
        new = old if session.get(db.Claim, old) is None else db.new_id("clm")
        remap[old] = known[data["fingerprint"]] = new
        session.add(db.Claim(id=new, report_id=report.id, data=data | {"id": new}))
    added = []
    for widget in map(ids.copied, chosen):
        content = json.loads(json.dumps(widget["content"]))
        content = json.loads(replace_ids(json.dumps(content), remap))
        made = [stored[old] | {"id": remap[old]} for old in claim_ids(widget["content"]) if old in stored]
        row = db.Widget(id=db.new_id("wid"), position=len(page.widgets), type=widget["type"], title=widget["title"],
                        state="draft", width="full" if widget["type"] == "chart" else "half", row_version=1, schema_version=1,
                        plan=widget["plan"], content=content, source_line=builders.source_line(made) if made else None,
                        layout=widget.get("layout"))
        page.widgets.append(row)
        added.append(row)
        message.body = {**message.body, "added": {**(message.body.get("added") or {}),
                                                  widget["id"]: [*(message.body.get("added") or {}).get(widget["id"], []),
                                                                 {"report_id": report.id, "widget_id": row.id}]}}
    # A chat with no report yet belongs to this one from now on, so opening the chat opens the report.
    talk = own_chat(session, user, body.chat_id)
    talk.report_id = talk.report_id or report.id
    session.flush()
    session.expire(report)
    verifier.run(report)
    report.updated_at = now
    session.commit()
    job_id = lay_out(session, request, report, structure.suggested(len(shown["request"]["economies"]))) \
        if id == "new" and body.organize else None
    return {"report_id": report.id, "job_id": job_id, "widgets": [schema_widget(row) for row in added]}


def claim_ids(content) -> list[str]:
    """The claims a content names, in the order they appear."""
    found = []

    def walk(node):
        if isinstance(node, dict):
            if "claim" in node:
                found.append(node["claim"])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)
    walk(content)
    return list(dict.fromkeys(found))


def replace_ids(text: str, remap: dict) -> str:
    for old, new in remap.items():
        if old != new:
            text = text.replace(f'"{old}"', f'"{new}"')
    return text


def schema_widget(row: db.Widget) -> dict:
    from app.schemas import Widget
    return Widget.model_validate(row, from_attributes=True).model_dump(mode="json", by_alias=True)
