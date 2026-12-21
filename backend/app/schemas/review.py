from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domain.srs import Rating

Text = Annotated[str, Field(min_length=1, max_length=500)]


class PageRange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page_from: int = Field(ge=1)
    page_to: int = Field(ge=1)

    @model_validator(mode="after")
    def _order(self) -> "PageRange":
        if self.page_to < self.page_from:
            raise ValueError("page_to must not be before page_from")
        return self


class FlashcardDraftIn(BaseModel):
    """Make cards from some slides of one file: one range (the slide reader)
    or the few ranges a chat answer came from."""

    model_config = ConfigDict(extra="forbid")

    ranges: Annotated[list[PageRange], Field(min_length=1, max_length=5)]


class FlashcardOut(BaseModel):
    id: UUID
    material_id: UUID
    file_name: str
    course_name: str
    page: int
    card_type: Literal["qa", "cloze"]
    front: str
    back: str
    status: Literal["draft", "active"]
    next_review: datetime | None = None


class FlashcardDraftOut(BaseModel):
    """Cards the AI wrote, not kept yet: the student picks which to keep."""

    cards: list[FlashcardOut]


class FlashcardKeepIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    card_ids: Annotated[list[UUID], Field(min_length=1, max_length=30)]


class FlashcardKeepOut(BaseModel):
    kept: int


class FlashcardUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    front: Text
    back: Text


class ReviewCardOut(BaseModel):
    front: str
    back: str
    card_type: Literal["qa", "cloze"]


class ReviewQuestionOut(BaseModel):
    """A missed quiz question. Choice questions are checked in the browser
    (the right answer is the student's own to see again); short ones are
    revealed and self-rated."""

    type: Literal["mcq", "short", "true_false", "multi"]
    question: str
    options: list[str] | None
    correct_index: int | None
    correct_indexes: list[int] | None
    reference_answer: str
    explanation: str


class ReviewItemOut(BaseModel):
    id: UUID
    item_type: Literal["flashcard", "question"]
    course_id: UUID
    course_name: str
    material_id: UUID | None
    file_name: str | None
    page: int | None
    new: bool  # never reviewed before
    card: ReviewCardOut | None = None
    question: ReviewQuestionOut | None = None


class ReviewDueOut(BaseModel):
    due: int  # everything due today, beyond this session's items too
    items: list[ReviewItemOut]


class ReviewCountOut(BaseModel):
    due: int


class ReviewAnswerIn(BaseModel):
    """rating: how well a card or short answer was remembered. verdict: a
    choice question checked in the browser."""

    model_config = ConfigDict(extra="forbid")

    rating: Rating | None = None
    verdict: Literal["correct", "partially_correct", "wrong"] | None = None

    @model_validator(mode="after")
    def _one(self) -> "ReviewAnswerIn":
        if (self.rating is None) == (self.verdict is None):
            raise ValueError("Send either rating or verdict")
        return self


class ReviewAnswerOut(BaseModel):
    interval_days: int
    next_review: datetime
