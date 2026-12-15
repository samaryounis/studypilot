from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.common import CitationOut

QuestionType = Literal["mcq", "short", "true_false"]
Verdict = Literal["correct", "partially_correct", "wrong"]


class QuizCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    material_id: UUID
    page_from: Annotated[int, Field(ge=1)] | None = None
    page_to: Annotated[int, Field(ge=1)] | None = None
    count: Annotated[int, Field(ge=1, le=10)] = 3
    types: Annotated[list[QuestionType], Field(min_length=1)] | None = None

    @model_validator(mode="after")
    def _range_in_order(self):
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


class QuizItemOut(BaseModel):
    id: UUID
    position: int
    type: QuestionType
    question: str
    options: list[str] | None
    status: Literal["pending", "answered"]
    result: ItemResultOut | None = None  # only once answered: no peeking


class QuizOut(BaseModel):
    id: UUID
    course_id: UUID
    material_id: UUID | None
    page_from: int | None
    page_to: int | None
    status: Literal["in_progress", "finished"]
    score: float | None
    items: list[QuizItemOut]


class AnswerSubmit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quiz_item_id: UUID
    answer_text: Annotated[str, Field(max_length=4000)] | None = None
    selected_index: Annotated[int, Field(ge=0, le=3)] | None = None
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
