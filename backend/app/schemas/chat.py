from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import CitationOut


class ThreadCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    course_id: UUID


class ThreadOut(BaseModel):
    id: UUID
    course_id: UUID
    title: str | None
    created_at: datetime
    updated_at: datetime


class ChatActionOut(BaseModel):
    """Something the chat did: a task or event it added to the planner (shown
    under its reply, with Undo), or a study session it started or found (a
    link to it)."""

    kind: Literal["task", "event", "study"]
    id: UUID
    title: str
    when: str | None
    reminder: bool


class MessageOut(BaseModel):
    id: UUID
    role: Literal["user", "assistant"]
    content: str
    # Assistant messages only (same values as AskResponse.status).
    # "planner": a reply about the student's events and tasks, not the slides.
    status: Literal["answered", "partial", "not_found", "chat", "planner", "study", "slides"] | None
    citations: list[CitationOut]
    missing_info: str | None
    actions: list[ChatActionOut] = []
    created_at: datetime


class SendMessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: Annotated[str, Field(min_length=1, max_length=1000)]
    material_id: UUID | None = None


class SendMessageOut(BaseModel):
    """The saved question and the tutor's saved reply."""

    user_message: MessageOut
    assistant_message: MessageOut
    thread: ThreadOut


# Events of the streaming endpoint (POST /chat/threads/{id}/messages/stream),
# sent as Server-Sent Events: "token" {text}, "reset" {}, "done" (SendMessageOut)
# and "error" {code, message}.


class StreamToken(BaseModel):
    """More of the reply: append it to what was shown."""

    text: str


class StreamReset(BaseModel):
    """The model started its reply again: clear what was shown."""
