"""Past papers (an old exam from the course's doctor) and exams like them."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.exam import MAX_MINUTES, MIN_MINUTES, ExamQuestionType

PaperStatus = Literal["reading", "writing", "ready", "failed"]


class PaperSlotOut(BaseModel):
    """One choice question of the old exam, as the AI read it."""

    number: str
    type: ExamQuestionType
    idea: str
    # The course's files don't cover its idea: exams leave it out.
    missing: bool
    ready: bool  # a question like it is written


class PastPaperOut(BaseModel):
    id: UUID
    course_id: UUID
    status: PaperStatus
    error: str | None
    title: str  # as printed on the paper, else the file's name
    file_name: str
    pages: int
    created_at: datetime
    # Printed on the paper, when it says (the whole paper's time).
    duration_minutes: int | None
    # For an exam of the questions that are ready (written questions and
    # missing ones left out).
    suggested_minutes: int
    style: list[str]  # how the doctor asks, in a few notes
    other_questions: int  # written questions on the paper, left out
    question_count: int  # choice questions found
    ready_count: int  # of them, with a question like it written: an exam's size
    type_counts: dict[str, int]  # of the ready ones
    slots: list[PaperSlotOut]
    exams_taken: int
    busy: bool  # the AI is reading it or writing questions right now


class PaperExamCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    duration_minutes: Annotated[int, Field(ge=MIN_MINUTES, le=MAX_MINUTES)]
