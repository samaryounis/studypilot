"""Events, tasks, reminders and notifications (spec §6.10–6.11)."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator

EventType = Literal["quiz", "project", "assignment", "deadline", "exam", "other"]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
MAX_REMINDERS = 5
WEEK_MINUTES = 7 * 24 * 60


class ReminderSpec(BaseModel):
    """Either "this long before" (moves with the event) or a fixed time."""

    model_config = ConfigDict(extra="forbid")

    before_minutes: int | None = Field(default=None, ge=0, le=4 * WEEK_MINUTES)
    at: AwareDatetime | None = None

    @model_validator(mode="after")
    def _one(self) -> "ReminderSpec":
        if (self.before_minutes is None) == (self.at is None):
            raise ValueError("Give before_minutes or at, not both")
        return self


class ReminderIn(ReminderSpec):
    event_id: UUID | None = None
    task_id: UUID | None = None

    @model_validator(mode="after")
    def _target(self) -> "ReminderIn":
        if (self.event_id is None) == (self.task_id is None):
            raise ValueError("Give event_id or task_id")
        return self


class ReminderOut(BaseModel):
    id: UUID
    remind_at: datetime
    before_minutes: int | None
    sent: bool


class EventIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title
    type: EventType
    starts_at: AwareDatetime
    all_day: bool = False
    course_id: UUID | None = None
    notes: Notes | None = None
    reminders: Annotated[list[ReminderSpec], Field(max_length=MAX_REMINDERS)] = []


class EventUpdate(BaseModel):
    """Only the fields sent change. course_id or notes sent as null clear them."""

    model_config = ConfigDict(extra="forbid")

    title: Title | None = None
    type: EventType | None = None
    starts_at: AwareDatetime | None = None
    all_day: bool | None = None
    course_id: UUID | None = None
    notes: Notes | None = None


class EventOut(BaseModel):
    id: UUID
    title: str
    type: EventType
    starts_at: datetime
    all_day: bool
    course_id: UUID | None
    course_name: str | None
    course_color: str | None
    notes: str | None
    done: bool
    source: str
    reminders: list[ReminderOut]


class TaskIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title
    notes: Notes | None = None
    due_at: AwareDatetime | None = None
    all_day: bool = False
    course_id: UUID | None = None
    reminders: Annotated[list[ReminderSpec], Field(max_length=MAX_REMINDERS)] = []


class TaskUpdate(BaseModel):
    """Only the fields sent change. due_at, course_id or notes sent as null
    clear them."""

    model_config = ConfigDict(extra="forbid")

    title: Title | None = None
    notes: Notes | None = None
    due_at: AwareDatetime | None = None
    all_day: bool | None = None
    course_id: UUID | None = None


class TaskOut(BaseModel):
    id: UUID
    title: str
    notes: str | None
    due_at: datetime | None
    all_day: bool
    course_id: UUID | None
    course_name: str | None
    course_color: str | None
    done: bool
    source: str
    reminders: list[ReminderOut]


class DoneIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    done: bool


class TasksDoneIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ids: Annotated[list[UUID], Field(min_length=1, max_length=100)]
    done: bool


class TasksDoneOut(BaseModel):
    changed: int


class NotificationOut(BaseModel):
    id: UUID
    kind: str
    title: str
    body: str | None
    link: str | None
    read: bool
    created_at: datetime


class NotificationCountOut(BaseModel):
    unread: int
