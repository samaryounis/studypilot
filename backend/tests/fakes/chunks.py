"""Lightweight stand-ins for retrieved chunks, for tests without a database."""

import uuid
from types import SimpleNamespace

from app.core.types import RetrievalResult, ScoredChunk


def hit(
    text: str,
    page: int = 1,
    title: str | None = "Title",
    file_name: str = "Lecture.pdf",
    page_end: int | None = None,
    source_kind: str = "body",
    token_count: int | None = None,
) -> ScoredChunk:
    chunk = SimpleNamespace(
        id=uuid.uuid4(),
        material_id=uuid.UUID(int=1),
        page_start=page,
        page_end=page_end or page,
        title=title,
        section_title=None,
        text=text,
        source_kind=source_kind,
        token_count=token_count or max(1, len(text) // 4),
    )
    return ScoredChunk(chunk=chunk, file_name=file_name)


class StubRetriever:
    def __init__(self, result: RetrievalResult):
        self.result = result
        self.calls = 0
        self.queries: list[str] = []

    async def retrieve(self, query, course_ids, material_id=None, top_k=8) -> RetrievalResult:
        self.calls += 1
        self.queries.append(query)
        return self.result
