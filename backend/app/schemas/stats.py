"""Statistics (spec §6.14, F16). Counts come from the answers, quizzes, mock
exams and reviews already saved, and study minutes from the heartbeats the
study pages send. Days are the student's own local dates."""

import datetime as dt
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

MAX_BEAT_SECONDS = 60  # a heartbeat is sent every 30 seconds
QuestionType = Literal["mcq", "true_false", "short", "multi"]


class HeartbeatIn(BaseModel):
    """Seconds of active study since the last heartbeat, on a page of a course."""

    model_config = ConfigDict(extra="forbid")

    course_id: UUID | None = None
    active_seconds: int = Field(ge=1, le=MAX_BEAT_SECONDS)
    # On a study session's page: its time too, for the session's summary.
    study_session_id: UUID | None = None


class ActivityDayOut(BaseModel):
    date: dt.date
    minutes: int | None  # None before study time was timed for the student
    questions: int  # questions answered
    accuracy: float | None  # 0-1, the average score of the answers; None without answers
    quizzes: int  # quizzes and mock exams finished
    reviews: int  # review cards answered
    qualifying: bool  # a study day: counts for the streak (all courses)


class TypeAccuracyOut(BaseModel):
    type: QuestionType
    answered: int
    accuracy: float  # 0-1


class MasteryRowOut(BaseModel):
    """A topic of the chosen course, or a whole course when none is chosen."""

    course_id: UUID
    topic_id: UUID | None
    name: str
    mastery: float | None  # 0-1, None before the first answer
    answered: int  # questions answered at least once


class StatsOverviewOut(BaseModel):
    course_id: UUID | None
    start: dt.date
    end: dt.date
    timed_from: dt.date | None  # the first day study time was timed
    minutes: int
    questions: int
    accuracy: float | None
    quizzes: int
    exams: int
    reviews: int
    by_type: list[TypeAccuracyOut]
    mastery: list[MasteryRowOut]  # now, from every answer so far (not only the range)


class WeakTopicOut(BaseModel):
    topic_id: UUID
    course_id: UUID
    course_name: str
    name: str
    mastery: float | None
    answered: int
    recent_errors: int  # wrong or half-right answers in the last 14 days
    material_id: UUID
    page_from: int
    page_to: int
