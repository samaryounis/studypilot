from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ChatImportOut(BaseModel):
    id: UUID
    format: str
    message_count: int
    first_at: datetime
    last_at: datetime
    expires_at: datetime
    created_at: datetime


class SummaryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # The last day, 2 or 3 days, a week, two weeks or a month of the chat.
    days: Literal[1, 2, 3, 7, 14, 30] = 1


class SummaryItemOut(BaseModel):
    id: UUID
    kind: Literal["deadline", "action", "announcement"]
    text: str
    # The student's course it is about, when one fits (still theirs).
    course_id: UUID | None
    course_name: str | None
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
    """The Group page: the student's imported chat, and their latest summary."""

    chat_import: ChatImportOut | None
    summary: SummaryOut | None
    summaries_left_today: int | None  # None: no limit (site admin)


class AcceptOut(BaseModel):
    kind: Literal["event", "task"]
    id: UUID
