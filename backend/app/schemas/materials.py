from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

MaterialKind = Literal["slides", "notes", "book", "other"]


class MaterialOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    course_id: UUID
    file_name: str
    kind: str
    page_count: int | None
    status: str
    error_message: str | None = None
    created_at: datetime


class MaterialUploadedOut(BaseModel):
    material_id: UUID
    status: str


class MaterialStatusOut(BaseModel):
    status: str
    progress_pct: int
    error_message: str | None


class PageChunkOut(BaseModel):
    chunk_id: UUID
    source_kind: str
    text: str


class PageContentOut(BaseModel):
    material_id: UUID
    page: int
    title: str | None
    chunks: list[PageChunkOut]
    prev: int | None
    next: int | None
