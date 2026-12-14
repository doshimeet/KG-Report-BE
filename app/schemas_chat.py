"""The payload models of chats, documents and images."""
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from app.schemas import Model, Timestamp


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
    quotes: list[Quote] = []
    # The question of the parser while the request is incomplete: {topic, suggestions, unclear}.
    question: dict | None = None
    # The request the reply was made for: {economies, indicators, period}.
    request: dict | None = None
    # Widgets in the shape of the canvas, so that one moves to a report unchanged.
    widgets: list[dict] = []
    # Which reports each widget went to: {widget id: [{report_id, widget_id}]}.
    added: dict = {}
    error: dict | None = None


class FromChat(Model):
    chat_id: str
    message_id: str
    widget_ids: list[str] = Field(min_length=1, max_length=20)
    page_id: str | None = None


class FromChatReply(Model):
    report_id: str
    widgets: list[dict]
