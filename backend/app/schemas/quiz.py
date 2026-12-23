from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.common import CitationOut

QuestionType = Literal["mcq", "short", "true_false", "multi"]
# Quiz questions have 4 options; ones like a past paper's up to 6 (the
# doctor's own number). The services check against the question's options.
MAX_OPTIONS = 6
OptionIndex = Annotated[int, Field(ge=0, lt=MAX_OPTIONS)]
MAX_QUIZ_QUESTIONS = 99  # "fewer than 100"
MAX_MINUTES = 24 * 60  # for a time limit, and for each extra-time request
Verdict = Literal["correct", "partially_correct", "wrong"]


class QuizCreate(BaseModel):
    """One or more files of the same course. A slide range needs exactly one
    file (slide numbers mean nothing across files). material_id is the older
    one-file form, kept so existing callers still work."""

    model_config = ConfigDict(extra="forbid")

    material_ids: Annotated[list[UUID], Field(min_length=1, max_length=10)] | None = None
    material_id: UUID | None = None
    page_from: Annotated[int, Field(ge=1)] | None = None
    page_to: Annotated[int, Field(ge=1)] | None = None
    count: Annotated[int, Field(ge=1, le=MAX_QUIZ_QUESTIONS)] = 3
    types: Annotated[list[QuestionType], Field(min_length=1)] | None = None
    # How many of each type, e.g. {"mcq": 5, "true_false": 3}. Replaces count
    # and types: the total is the quiz length.
    counts: dict[QuestionType, Annotated[int, Field(ge=0, le=MAX_QUIZ_QUESTIONS)]] | None = None
    # Optional. With it, the quiz ends by itself when the time runs out.
    time_limit_minutes: Annotated[int, Field(ge=1, le=MAX_MINUTES)] | None = None

    @model_validator(mode="after")
    def _check(self):
        if (self.material_ids is None) == (self.material_id is None):
            raise ValueError("Give material_ids (one or more files) or material_id, not both")
        if self.material_ids is None:
            self.material_ids = [self.material_id]
        self.material_ids = list(dict.fromkeys(self.material_ids))  # no duplicates
        self.material_id = None
        if self.counts is not None:
            if self.types is not None:
                raise ValueError("Give counts or types, not both")
            self.counts = {t: k for t, k in self.counts.items() if k > 0}
            total = sum(self.counts.values())
            if not 1 <= total <= MAX_QUIZ_QUESTIONS:
                raise ValueError(f"Ask for 1 to {MAX_QUIZ_QUESTIONS} questions in total")
            self.count = total
        if len(self.material_ids) > 1 and (self.page_from or self.page_to):
            raise ValueError("A slide range works with one file only")
        if len(self.material_ids) > self.count:
            raise ValueError(
                f"Pick at most {self.count} files for {self.count} questions, or ask for more"
            )
        if self.page_from and self.page_to and self.page_from > self.page_to:
            raise ValueError("page_from must not be after page_to")
        return self


class ItemResultOut(BaseModel):
    verdict: Verdict
    score: float
    explanation: str
    correct_answer: str
    your_answer: str | None
    citation: CitationOut | None
    # Choice questions: the option picked (None if not answered) and the right one.
    selected_index: int | None = None
    correct_index: int | None = None
    # Multiple-answer questions: every option picked, and every right one.
    selected_indexes: list[int] | None = None
    correct_indexes: list[int] | None = None
    answered: bool = True  # False: the quiz ended before this was answered


class QuizItemOut(BaseModel):
    id: UUID
    position: int
    type: QuestionType
    question: str
    options: list[str] | None
    status: Literal["pending", "answered"]
    # Once answered, or for every item once the quiz is finished (unanswered
    # ones then show the right answer, scored 0). Never before: no peeking.
    result: ItemResultOut | None = None


class QuizOut(BaseModel):
    id: UUID
    course_id: UUID
    material_id: UUID | None  # the file, when the quiz covers one file
    material_ids: list[UUID]  # every file the quiz covers
    page_from: int | None
    page_to: int | None
    status: Literal["in_progress", "finished"]
    score: float | None
    items: list[QuizItemOut]
    # Timed quizzes: the limit chosen and when the quiz ends. server_time lets
    # the browser count down correctly even if the device clock is off.
    time_limit_sec: int | None = None
    deadline_at: datetime | None = None
    server_time: datetime


class ExtraTimeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    minutes: Annotated[int, Field(ge=1, le=MAX_MINUTES)]


class QuizTimeOut(BaseModel):
    deadline_at: datetime
    server_time: datetime


class AnswerSubmit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quiz_item_id: UUID
    answer_text: Annotated[str, Field(max_length=4000)] | None = None
    selected_index: OptionIndex | None = None
    # Multiple-answer questions: every option ticked (none = no answer).
    selected_indexes: Annotated[list[OptionIndex], Field(max_length=MAX_OPTIONS)] | None = None
    time_spent_sec: Annotated[int, Field(ge=0, le=86400)] | None = None


class AnswerFeedbackOut(BaseModel):
    verdict: Verdict
    score: float
    explanation: str
    correct_answer: str
    matched_points: list[str]
    missing_points: list[str]
    citation: CitationOut | None
    next_item: QuizItemOut | None


class ItemScoreOut(BaseModel):
    item_id: UUID
    position: int
    verdict: Verdict | None  # None = not answered (counts as 0)
    score: float


class QuizFinishOut(BaseModel):
    quiz_id: UUID
    score: float
    answered: int
    total: int
    per_item: list[ItemScoreOut]
