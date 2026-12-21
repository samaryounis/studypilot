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


class MessageOut(BaseModel):
    id: UUID
    role: Literal["user", "assistant"]
    content: str
    # Assistant messages only (same values as AskResponse.status).
    status: Literal["answered", "partial", "not_found", "chat"] | None
    citations: list[CitationOut]
    missing_info: str | None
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
