from datetime import date
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.quiz import MAX_MINUTES, MAX_QUIZ_QUESTIONS


class WeakSpotOut(BaseModel):
    """A slide whose questions the student keeps missing."""

    label: str  # the slide's title, or where it is (as `where`)
    where: str  # "Slide 12 - Lecture 1 - Software Engineering"
    wrong: int  # questions from it whose latest answer was not right
    material_id: UUID
    file_name: str
    page: int


class CourseProgressOut(BaseModel):
    course_id: UUID
    mastery: float | None  # 0-1, None before the first answer
    week_change: float | None  # mastery now minus a week ago; None if nothing to compare
    answered: int  # questions answered at least once
    weak_spots: list[WeakSpotOut]
    to_review: int  # every question whose latest answer was not right


class DayOut(BaseModel):
    date: date
    active: bool


class TodayOut(BaseModel):
    """Today so far, against the study-day rule (spec §5.6)."""

    minutes: int  # active study minutes
    quizzes: int  # quizzes and mock exams finished
    reviews: int  # review cards answered


class StreakOut(BaseModel):
    current: int
    longest: int  # the most study days in a row ever
    today_done: bool
    today: TodayOut
    week: list[DayOut]  # the last seven days, oldest first


class ReviewQuizCreate(BaseModel):
    """A quiz of the questions the student got wrong last time."""

    model_config = ConfigDict(extra="forbid")

    course_id: UUID
    count: Annotated[int, Field(ge=1, le=MAX_QUIZ_QUESTIONS)] = 10
    time_limit_minutes: Annotated[int, Field(ge=1, le=MAX_MINUTES)] | None = None
