"""Study Partner Mode (spec §6.7): study sessions and their sections."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

from app.schemas.quiz import QuizOut

SessionState = Literal["reading", "quizzing", "done", "abandoned"]
SectionStatus = Literal["pending", "reading", "quizzing", "completed"]
TopicHint = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class StudyStartRequest(BaseModel):
    """Where to start: a topic picked on the roadmap, a topic named in words
    ("normalization"), or neither (the first topic that still needs work)."""

    model_config = ConfigDict(extra="forbid")

    course_id: UUID
    topic_id: UUID | None = None
    topic_hint: TopicHint | None = None
    restudy: bool = False  # also the topics she already knows well

    @model_validator(mode="after")
    def _one_start(self):
        if self.topic_id is not None and self.topic_hint is not None:
            raise ValueError("Give topic_id or topic_hint, not both")
        return self


class StudySectionOut(BaseModel):
    id: UUID
    position: int  # 1, 2… in the path
    title: str  # the topic's name, with (2/3) when it is cut in parts
    topic_id: UUID | None  # None if the topic was deleted since
    topic_name: str
    material_id: UUID
    file_name: str
    page_from: int
    page_to: int
    status: SectionStatus
    quiz_id: UUID | None
    score: float | None  # its quiz score once completed (None: no quiz)


class SessionSummaryOut(BaseModel):
    sections_done: int
    sections_total: int
    avg_score: float | None  # the section quizzes' average
    minutes: int  # active study time on the session page
    weak_topics: list[str]  # a section quiz under 70%
    next_steps: list[str]


class StudySessionOut(BaseModel):
    id: UUID
    course_id: UUID
    course_name: str
    state: SessionState
    why_this_order: str
    current_position: int
    sections: list[StudySectionOut]
    current_section: StudySectionOut | None  # None once the session has ended
    started_at: datetime
    ended_at: datetime | None
    summary: SessionSummaryOut | None  # once done


class StudySessionBriefOut(BaseModel):
    """A session to resume ("Continue studying")."""

    id: UUID
    course_id: UUID
    course_name: str
    state: SessionState
    current_title: str | None
    sections_done: int
    sections_total: int
    updated_at: datetime


class SectionCompleteOut(BaseModel):
    """ "I finished this section": its quiz, or None when its slides have no
    text to ask about (the section then counts as done and the session moved on)."""

    quiz: QuizOut | None
    session: StudySessionOut
