"""Mock exams (spec §6.10). The questions are the quiz's choice types, graded
by code the moment the exam is submitted, so results need no waiting."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.common import CitationOut
from app.schemas.quiz import MAX_OPTIONS, OptionIndex, Verdict

ExamQuestionType = Literal["mcq", "true_false", "multi"]
MIN_QUESTIONS, MAX_QUESTIONS = 5, 60
MIN_MINUTES, MAX_MINUTES = 10, 180


class ExamCreate(BaseModel):
    """The parts to cover: topics, and whole files (for files without topics
    yet). Neither: the whole course."""

    model_config = ConfigDict(extra="forbid")

    course_id: UUID
    duration_minutes: Annotated[int, Field(ge=MIN_MINUTES, le=MAX_MINUTES)]
    # How many of each type, e.g. {"mcq": 20, "true_false": 5, "multi": 5}.
    counts: dict[ExamQuestionType, Annotated[int, Field(ge=0, le=MAX_QUESTIONS)]]
    topic_ids: Annotated[list[UUID], Field(max_length=1000)] | None = None
    material_ids: Annotated[list[UUID], Field(max_length=100)] | None = None

    @model_validator(mode="after")
    def _check(self):
        self.counts = {t: k for t, k in self.counts.items() if k > 0}
        if not MIN_QUESTIONS <= sum(self.counts.values()) <= MAX_QUESTIONS:
            raise ValueError(f"Ask for {MIN_QUESTIONS} to {MAX_QUESTIONS} questions in total")
        if self.topic_ids is not None:
            self.topic_ids = list(dict.fromkeys(self.topic_ids))
        if self.material_ids is not None:
            self.material_ids = list(dict.fromkeys(self.material_ids))
        return self

    @property
    def total(self) -> int:
        return sum(self.counts.values())


class ExamAnswerSave(BaseModel):
    """The whole state of one question, saved as the student goes: the
    answer (none = not answered yet) and the "come back to this" flag."""

    model_config = ConfigDict(extra="forbid")

    selected_index: OptionIndex | None = None
    selected_indexes: Annotated[list[OptionIndex], Field(max_length=MAX_OPTIONS)] | None = None
    flagged: bool = False


class ExamItemResultOut(BaseModel):
    verdict: Verdict
    score: float
    explanation: str
    correct_answer: str
    your_answer: str | None
    correct_index: int | None = None
    correct_indexes: list[int] | None = None
    citation: CitationOut | None
    answered: bool


class ExamItemOut(BaseModel):
    id: UUID
    position: int
    type: ExamQuestionType
    question: str
    options: list[str]
    topic: str
    selected_index: int | None
    selected_indexes: list[int] | None
    flagged: bool
    # Only once the exam is graded: no peeking while it runs.
    result: ExamItemResultOut | None = None


class TopicScoreOut(BaseModel):
    topic_id: UUID | None  # None: a file without topics, or a deleted topic
    name: str
    score: float
    max_score: int
    pct: float


class ExamOut(BaseModel):
    id: UUID
    course_id: UUID
    status: Literal["in_progress", "graded"]
    duration_minutes: int
    started_at: datetime
    ends_at: datetime
    # The browser counts down to ends_at from the server's clock, so a
    # device whose clock is off still shows the right time left.
    server_time: datetime
    submitted_at: datetime | None
    ended_by: Literal["student", "time"] | None
    answered: int
    score: float | None
    max_score: int
    pct: float | None
    per_topic: list[TopicScoreOut]  # once graded
    items: list[ExamItemOut]
    # An exam like a past paper: which one (the title as it was).
    past_paper_id: UUID | None = None
    paper_title: str | None = None


class ExamHistoryItem(BaseModel):
    id: UUID
    course_id: UUID
    status: Literal["in_progress", "graded"]
    started_at: datetime
    ends_at: datetime
    duration_minutes: int
    question_count: int
    answered: int
    ended_by: Literal["student", "time"] | None
    score: float | None
    max_score: int
    pct: float | None
    past_paper_id: UUID | None = None
    paper_title: str | None = None
