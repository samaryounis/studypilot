"""SearchService: search the materials without any LLM (L3)."""

from dataclasses import asdict
from uuid import UUID

from app.ai.rag.answerer import GroundedAnswerer
from app.ai.rag.retriever import HybridRetriever
from app.schemas.common import CitationOut
from app.schemas.search import (
    AskRequest,
    AskResponse,
    SearchRequest,
    SearchResponse,
    SearchResultOut,
)
from app.services.access_service import AccessService

SNIPPET_CHARS = 200


class SearchService:
    def __init__(
        self, retriever: HybridRetriever, answerer: GroundedAnswerer, access: AccessService
    ):
        self.retriever = retriever
        self.answerer = answerer
        self.access = access

    async def search(self, user_id: UUID, req: SearchRequest) -> SearchResponse:
        course_ids = await self._resolve_courses(user_id, req.course_id)
        result = await self.retriever.retrieve(
            req.query, course_ids, material_id=req.material_id, top_k=req.top_k
        )
        return SearchResponse(
            results=[
                SearchResultOut(
                    chunk_id=hit.chunk.id,
                    material_id=hit.chunk.material_id,
                    file_name=hit.file_name,
                    page_start=hit.chunk.page_start,
                    page_end=hit.chunk.page_end,
                    title=hit.chunk.title,
                    snippet=_snippet(hit.chunk.text),
                    score=round(hit.fused_score, 6),
                    vector_score=hit.vector_score,
                    keyword_rank=hit.keyword_rank,
                )
                for hit in result.chunks
            ]
        )

    async def ask(self, user_id: UUID, req: AskRequest) -> AskResponse:
        """A grounded answer with citations, or the fixed not-found message."""
        course_ids = await self._resolve_courses(user_id, req.course_id)
        result = await self.answerer.answer(
            req.question, course_ids, material_id=req.material_id, feature="ask"
        )
        return AskResponse(
            status=result.status,
            answer=result.answer,
            citations=[CitationOut(**asdict(c)) for c in result.citations],
            missing_info=result.missing_info,
        )

    async def _resolve_courses(self, user_id: UUID, course_id: UUID | None) -> list[UUID]:
        """One course if given (membership checked), else all of the user's courses."""
        if course_id is not None:
            await self.access.get_access(user_id, course_id)
            await self.access.ensure_not_in_exam(user_id, course_id)
            return [course_id]
        return [
            c
            for c in await self.access.course_ids_for(user_id)
            if not await self.access.in_exam(user_id, c)
        ]


def _snippet(text: str) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= SNIPPET_CHARS else flat[: SNIPPET_CHARS - 1].rstrip() + "…"
