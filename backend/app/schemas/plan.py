"""Study plans (spec §6.11). A plan is made by code (no AI), so every call
answers at once. Checks a student should read in words (a date in the past,
no study time) are the service's; these are only the shapes."""

import datetime as dt
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

MAX_DAY_MINUTES = 720  # 12 hours
DayMinutes = Annotated[int, Field(ge=0, le=MAX_DAY_MINUTES)]
PlanItemType = Literal["learn", "review", "mock_exam"]


class WeekMinutes(BaseModel):
    """Study minutes for each day of the week."""

    model_config = ConfigDict(extra="forbid")

    mon: DayMinutes = 0
    tue: DayMinutes = 0
    wed: DayMinutes = 0
    thu: DayMinutes = 0
    fri: DayMinutes = 0
    sat: DayMinutes = 0
    sun: DayMinutes = 0


class PlanCreate(BaseModel):
    """The exam: a date, or one of the student's events (its date is used,
    and the plan follows it if it moves)."""

    model_config = ConfigDict(extra="forbid")

    course_id: UUID
    exam_date: dt.date | None = None
    exam_event_id: UUID | None = None
    minutes_by_weekday: WeekMinutes


class PlanItemUpdate(BaseModel):
    """Tick or untick an item, or move it to another day."""

    model_config = ConfigDict(extra="forbid")

    done: bool | None = None
    date: dt.date | None = None


class RegenerateRequest(BaseModel):
    """Make the plan again from a day (today when left out), keeping the
    ticked items; optionally with new study minutes or a new exam date."""

    model_config = ConfigDict(extra="forbid")

    from_date: dt.date | None = None
    minutes_by_weekday: WeekMinutes | None = None
    exam_date: dt.date | None = None


class PlanItemOut(BaseModel):
    id: UUID
    date: dt.date
    type: PlanItemType
    title: str  # the topic's name, or "Mock exam"
    minutes: int
    done: bool
    topic_id: UUID | None  # None for the mock exam, or once the topic is removed
    part: int | None = None  # a topic studied over several sittings: this one…
    parts: int | None = None  # …of these
    final: bool = False  # the light review of the weakest topics before the exam
    # Where the topic's slides are, to open them from the plan.
    material_id: UUID | None = None
    page_from: int | None = None
    page_to: int | None = None


class PlanDayOut(BaseModel):
    date: dt.date
    minutes: int
    done_minutes: int
    items: list[PlanItemOut]


class PlanOut(BaseModel):
    id: UUID
    course_id: UUID
    exam_date: dt.date
    exam_event_id: UUID | None
    minutes_by_weekday: WeekMinutes
    overloaded: bool
    coverage_pct: int
    overview_text: str
    created_at: dt.datetime
    today: dt.date  # in the student's time zone
    days_left: int  # until the exam
    total_minutes: int
    done_minutes: int
    behind_items: int  # not ticked, on days already past
    behind_minutes: int
    days: list[PlanDayOut]


class TodayPlanOut(BaseModel):
    """One course's plan on the home page: today's items and how far behind."""

    plan_id: UUID
    course_id: UUID
    course_name: str
    exam_date: dt.date
    days_left: int
    behind_items: int
    items: list[PlanItemOut]
