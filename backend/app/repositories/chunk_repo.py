"""Searchable content. Holds the two most performance-sensitive queries."""

from collections.abc import Sequence
from functools import reduce
from uuid import UUID

from sqlalchemy import case, delete, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert

from app.db.models import Chunk, Material
from app.ingestion.types import ChunkDraft
from app.repositories.base import BaseRepository


class ChunkRepository(BaseRepository):
    async def bulk_upsert(
        self, course_id: UUID, material_id: UUID, drafts: list[ChunkDraft]
    ) -> None:
        """Write a material's chunks. Safe to repeat: rows are keyed by
        (material_id, chunk_index). A chunk whose content changed loses its
        embedding so it gets re-embedded; unchanged chunks keep theirs."""
        if drafts:
            rows = [
                {
                    "course_id": course_id,
                    "material_id": material_id,
                    "chunk_index": d.chunk_index,
                    "page_start": d.page_start,
                    "page_end": d.page_end,
                    "title": d.title,
                    "section_title": d.section_title,
                    "source_kind": d.source_kind,
                    "text": d.text,
                    "embedding_text": d.embedding_text,
                    "token_count": d.token_count,
                    "content_hash": d.content_hash,
                    "needs_ocr": d.needs_ocr,
                }
                for d in drafts
            ]
            stmt = insert(Chunk).values(rows)
            changed = Chunk.content_hash != stmt.excluded.content_hash
            stmt = stmt.on_conflict_do_update(
                constraint="uq_chunks_material_chunk_index",
                set_={
                    **{
                        col: stmt.excluded[col]
                        for col in rows[0]
                        if col not in ("course_id", "material_id", "chunk_index")
                    },
                    "embedding": case((changed, None), else_=Chunk.embedding),
                    "embedding_model": case((changed, None), else_=Chunk.embedding_model),
                    "updated_at": func.now(),
                },
            )
            await self.session.execute(stmt)
        # Remove leftovers if the file now produces fewer chunks.
        await self.session.execute(
            delete(Chunk).where(Chunk.material_id == material_id, Chunk.chunk_index >= len(drafts))
        )

    @staticmethod
    def _needs_embedding(model: str):
        """No vector yet, or one made by another model (vectors from different
        models can't be compared, so switching models means re-embedding)."""
        return or_(Chunk.embedding.is_(None), Chunk.embedding_model.is_distinct_from(model))

    async def list_missing_embeddings(
        self, material_id: UUID, model: str, limit: int
    ) -> list[Chunk]:
        rows = await self.session.execute(
            select(Chunk)
            .where(Chunk.material_id == material_id, self._needs_embedding(model))
            .order_by(Chunk.chunk_index)
            .limit(limit)
        )
        return list(rows.scalars())

    async def set_embeddings(self, pairs: Sequence[tuple[UUID, list[float]]], model: str) -> None:
        for chunk_id, vector in pairs:
            await self.session.execute(
                update(Chunk)
                .where(Chunk.id == chunk_id)
                .values(embedding=vector, embedding_model=model)
            )

    async def count_missing_embeddings(self, material_id: UUID, model: str) -> int:
        return await self.session.scalar(
            select(func.count())
            .select_from(Chunk)
            .where(Chunk.material_id == material_id, self._needs_embedding(model))
        )

    async def materials_needing_embedding(self, model: str) -> list[UUID]:
        """Ready files with chunks the current embedding model hasn't embedded."""
        rows = await self.session.execute(
            select(Chunk.material_id)
            .join(Material, Material.id == Chunk.material_id)
            .where(Material.status == "ready", self._needs_embedding(model))
            .distinct()
        )
        return list(rows.scalars())

    async def count_for_material(self, material_id: UUID) -> int:
        return await self.session.scalar(
            select(func.count()).select_from(Chunk).where(Chunk.material_id == material_id)
        )

    def _searchable(self, query, course_ids: Sequence[UUID], material_id: UUID | None):
        """Every search is limited to the caller's courses and to ready files."""
        query = query.join(Material, Material.id == Chunk.material_id).where(
            Chunk.course_id.in_(course_ids),
            Material.status == "ready",
            Material.deleted_at.is_(None),
        )
        if material_id is not None:
            query = query.where(Chunk.material_id == material_id)
        return query

    async def vector_search(
        self,
        course_ids: Sequence[UUID],
        query_vector: list[float],
        model: str,
        top_k: int,
        material_id: UUID | None = None,
    ) -> list[tuple[Chunk, str, float]]:
        """Meaning-based half of search: (chunk, file_name, cosine similarity).
        Only vectors from the same model as the query are compared."""
        if not course_ids:
            return []
        distance = Chunk.embedding.cosine_distance(query_vector)
        query = self._searchable(
            select(Chunk, Material.file_name, (1 - distance).label("similarity")),
            course_ids,
            material_id,
        ).where(Chunk.embedding.is_not(None), Chunk.embedding_model == model)
        rows = await self.session.execute(query.order_by(distance, Chunk.id).limit(top_k))
        return [(chunk, file_name, float(sim)) for chunk, file_name, sim in rows.all()]

    async def keyword_search(
        self,
        course_ids: Sequence[UUID],
        terms: Sequence[str],
        top_k: int,
        material_id: UUID | None = None,
    ) -> list[tuple[Chunk, str, float]]:
        """Full-text half of search: chunks containing ANY of the terms, best
        first. Each term goes through plainto_tsquery, which accepts any text
        safely; the pieces are OR-ed together with the tsquery || operator."""
        if not course_ids or not terms:
            return []
        pieces = [func.plainto_tsquery("simple", term) for term in terms]
        tsquery = reduce(lambda a, b: a.op("||")(b), pieces)
        rank = func.ts_rank_cd(Chunk.tsv, tsquery)
        query = self._searchable(
            select(Chunk, Material.file_name, rank.label("rank")), course_ids, material_id
        ).where(Chunk.tsv.op("@@")(tsquery))
        rows = await self.session.execute(query.order_by(rank.desc(), Chunk.id).limit(top_k))
        return [(chunk, file_name, float(r)) for chunk, file_name, r in rows.all()]

    async def list_for_range(
        self, material_id: UUID, page_from: int | None = None, page_to: int | None = None
    ) -> list[Chunk]:
        """Chunks overlapping a page range (the whole file if no range)."""
        query = select(Chunk).where(Chunk.material_id == material_id)
        if page_from is not None:
            query = query.where(Chunk.page_end >= page_from)
        if page_to is not None:
            query = query.where(Chunk.page_start <= page_to)
        rows = await self.session.execute(query.order_by(Chunk.chunk_index))
        return list(rows.scalars())

    async def material_ids(self, chunk_ids: Sequence[UUID]) -> list[UUID]:
        """The files these chunks belong to."""
        if not chunk_ids:
            return []
        rows = await self.session.execute(
            select(Chunk.material_id).where(Chunk.id.in_(list(chunk_ids))).distinct()
        )
        return list(rows.scalars())

    async def get(self, chunk_id: UUID) -> Chunk | None:
        return await self._one_or_none(select(Chunk).where(Chunk.id == chunk_id))

    async def get_many(self, chunk_ids: Sequence[UUID]) -> list[Chunk]:
        if not chunk_ids:
            return []
        rows = await self.session.execute(select(Chunk).where(Chunk.id.in_(chunk_ids)))
        return list(rows.scalars())

    async def get_page(self, material_id: UUID, page: int) -> list[Chunk]:
        rows = await self.session.execute(
            select(Chunk)
            .where(
                Chunk.material_id == material_id,
                Chunk.page_start <= page,
                Chunk.page_end >= page,
            )
            .order_by(Chunk.chunk_index)
        )
        return list(rows.scalars())
