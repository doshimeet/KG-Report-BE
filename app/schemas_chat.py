"""The payload models of chats, documents and images."""
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from app.schemas import Model, Step, Timestamp


class DocumentOut(Model):
    id: str
    name: str
    type: str
    size_bytes: int
    status: Literal["processing", "ready", "failed"]
    # unreadable, too_large or unsupported_type, when the status is failed.
    failure_code: str | None = None
    created_at: Timestamp


class DocumentSearch(Model):
    document_ids: list[str] = Field(min_length=1, max_length=20)
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    limit: int = Field(3, ge=1, le=10)


class Quote(Model):
    document_id: str
    source: str
    text: str
    page: int | None = None
    # verified: the text is word for word in the document.
    verdict: Literal["verified"] | None = None


class ImageOut(Model):
    id: str
    type: str
    width: int
    height: int
    size_bytes: int
    created_at: Timestamp


class ChatOut(Model):
    id: str
    title: str
    updated_at: Timestamp
    archived: bool
    report_id: str | None
    document_id: str | None


class ChatPage(Model):
    items: list[ChatOut]
    next_cursor: str | None


class NewChat(Model):
    report_id: str | None = None
    document_id: str | None = None
    # Starts the chat with the request of the report and what was made from it.
    introduce: bool = False


class ChatEdit(Model):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)] | None = None
    archived: bool | None = None
    document_id: str | None = None


class NewMessage(Model):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
    document_id: str | None = None


class MessageAccepted(Model):
    message_id: str


class MessageOut(Model):
    id: str
    role: Literal["user", "assistant"]
    at: Timestamp
    text: str
    status: Literal["streaming", "done", "stopped", "failed"] | None = None
    agent: str | None = None
    model: str | None = None
    # Why no AI model answered, when model is rules: not_set_up, not_private, stopped, allowance, login, access, busy, timeout,
    # unreachable, service or answer (its answer could not be used).
    model_note: str | None = None
    quotes: list[Quote] = []
    # The question of the parser while the request is incomplete: {topic, suggestions, unclear}.
    question: dict | None = None
    # The request the reply was made for: {economies, indicators, period}.
    request: dict | None = None
    # Widgets in the shape of the canvas, so that one moves to a report unchanged.
    widgets: list[dict] = []
    # Which reports each widget went to: {widget id: [{report_id, widget_id}]}.
    added: dict = {}
    # What was done for the reply, step by step: the calls to Data360 among them.
    steps: list[Step] = []
    # Changes of the report the author can apply: {action, widget_id, element, title, value}, or, for what the report
    # covers, {action: request, period, economies}. Nothing changes until the front end applies one.
    changes: list[dict] = []
    # The last paragraph of text, when it closes a reply with data. null when the reply has none.
    closing: str | None = None
    # Messages ready to send, such as an answer to which widget is meant, or what to ask next.
    suggestions: list[str] = []
    error: dict | None = None


class FromChat(Model):
    chat_id: str
    message_id: str
    widget_ids: list[str] = Field(min_length=1, max_length=20)
    page_id: str | None = None
    # For a new report: true writes the suggested sections around the widgets. false: the report is its widgets alone.
    organize: bool = False


class FromChatReply(Model):
    report_id: str
    # The job that writes the sections. null when none was asked for.
    job_id: str | None = None
    widgets: list[dict]
