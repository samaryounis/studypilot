"""Small shared data containers (plan §3) passed between layers."""

from dataclasses import dataclass
from typing import Any
from uuid import UUID


@dataclass(frozen=True)
class CurrentUser:
    """The authenticated person. Built once per request by api/deps."""

    id: UUID
    email: str
    is_admin: bool = False  # a site admin (ADMIN_EMAILS), not a course admin


@dataclass(frozen=True)
class CourseAccess:
    """Result of a membership check, so services need not re-query."""

    course_id: UUID
    user_id: UUID
    role: str

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


@dataclass
class ScoredChunk:
    """One search hit and how it was found (useful for the relevance gate)."""

    chunk: Any  # db.models.Chunk; typed loosely so core/ imports nothing from db/
    file_name: str
    vector_score: float | None = None  # cosine similarity, 1.0 = identical
    keyword_rank: int | None = None  # 1 = best keyword match
    fused_score: float = 0.0


@dataclass
class RetrievalResult:
    chunks: list[ScoredChunk]
    best_similarity: float
    keyword_hits: int


@dataclass(frozen=True)
class SourceBundle:
    """The numbered sources shown to the LLM (S1...), kept to verify citations."""

    labels: dict[str, ScoredChunk]
    rendered_text: str


@dataclass(frozen=True)
class Citation:
    """The one citation shape used by the API, chat, quizzes and exams."""

    marker: str
    material_id: UUID
    file_name: str
    page_start: int
    page_end: int
    snippet: str
    viewer_url: str


@dataclass(frozen=True)
class ChatTurn:
    """One earlier message of a conversation, as the answerer sees it."""

    role: str  # user | assistant
    text: str


@dataclass(frozen=True)
class AnswerDraft:
    """The answer so far, while the model is still writing it. Only a preview:
    the GroundedResult that follows is the checked answer, and may differ."""

    text: str


@dataclass(frozen=True)
class GroundedResult:
    status: str  # answered | partial | not_found | chat
    answer: str
    citations: list[Citation]
    missing_info: str | None = None
    prompt_version: str | None = None


@dataclass(frozen=True)
class QuestionDraft:
    """A validated generated question, before it is saved to the bank."""

    chunk_id: UUID
    type: str
    difficulty: str
    question: str
    options: list[str] | None
    correct_index: int | None
    reference_answer: str
    key_points: list[str]
    explanation: str
    model: str
    prompt_version: str
    correct_indexes: list[int] | None = None  # multi only
    # Written like question paper_slot of a student's past paper (P12).
    past_paper_id: UUID | None = None
    paper_slot: int | None = None


@dataclass(frozen=True)
class GradeOutcome:
    """The single result of grading one answer."""

    verdict: str  # correct | partially_correct | wrong
    score: float
    explanation: str
    matched_points: list[str]
    missing_points: list[str]
    graded_by: str  # code | llm
