from uuid import UUID

from pydantic import BaseModel


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict | None = None


class ErrorBody(BaseModel):
    error: ErrorDetail


class HealthOut(BaseModel):
    status: str
    db: str
    version: str


class CitationOut(BaseModel):
    marker: str
    material_id: UUID
    file_name: str
    page_start: int
    page_end: int
    snippet: str
    viewer_url: str
