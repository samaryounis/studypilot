from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: Annotated[str, Field(min_length=1, max_length=500)]
    course_id: UUID | None = None
    material_id: UUID | None = None
    top_k: Annotated[int, Field(ge=1, le=20)] = 8


class SearchResultOut(BaseModel):
    chunk_id: UUID
    material_id: UUID
    file_name: str
    page_start: int
    page_end: int
    title: str | None
    snippet: str
    score: float
    vector_score: float | None
    keyword_rank: int | None


class SearchResponse(BaseModel):
    results: list[SearchResultOut]
