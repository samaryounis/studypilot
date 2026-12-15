"""Small shared data containers (plan §3) passed between layers."""

from dataclasses import dataclass
from typing import Any
from uuid import UUID


@dataclass(frozen=True)
class CurrentUser:
    """The authenticated person. Built once per request by api/deps."""

    id: UUID
    email: str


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
