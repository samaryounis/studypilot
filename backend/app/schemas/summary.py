from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ChatImportOut(BaseModel):
    id: UUID
    format: str
    message_count: int
    first_at: datetime
    last_at: datetime
    expires_at: datetime
    created_at: datetime
    mine: bool  # the student imported it (and can delete it)


class SummaryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    days: Annotated[int, Field(ge=1, le=3)] = 1


class SummaryItemOut(BaseModel):
    id: UUID
    kind: Literal["deadline", "action", "announcement"]
    text: str
    event_type: str | None
    due_at: datetime | None
    all_day: bool | None
    assignee: str | None
    author: str | None
    confidence: Literal["high", "medium", "low"]
    evidence: str | None
    message_at: datetime | None
    # The student's own decision: added to the planner, or dismissed.
    state: Literal["accepted", "dismissed"] | None
    event_id: UUID | None
    task_id: UUID | None


class SummaryOut(BaseModel):
    id: UUID
    days: int
    range_from: datetime
    range_to: datetime
    message_count: int
    short_summary: str
    created_at: datetime
    items: list[SummaryItemOut]


class GroupOut(BaseModel):
    """The Group tab: the chat currently imported, and the latest summary."""

    chat_import: ChatImportOut | None
    summary: SummaryOut | None
    summaries_left_today: int | None  # None: no limit (site admin)


class AcceptOut(BaseModel):
    kind: Literal["event", "task"]
    id: UUID
