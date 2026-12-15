"""IngestionPipeline: file -> parsed pages -> chunks -> embeddings (plan §9.7).

Status moves uploaded -> parsing -> embedding -> ready (or failed). Each step
runs in its own short transaction, so the status the UI polls is always
visible, and every step is safe to repeat after a crash or restart.
(The roadmap step from the spec is out of the MVP.)
"""

import logging
from datetime import timedelta
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.embeddings import Embedder
from app.core.clock import Clock
from app.core.errors import AppError, NotFound
from app.db.session import session_scope
from app.ingestion.chunker import Chunker
from app.ingestion.cleaner import TextCleaner
from app.ingestion.parsers.registry import ParserRegistry
from app.ingestion.storage import StorageClient
from app.repositories.chunk_repo import ChunkRepository
from app.repositories.course_repo import CourseRepository
from app.repositories.material_repo import MaterialRepository

logger = logging.getLogger(__name__)

EMBED_BATCH_SIZE = 50


class IngestionPipeline:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        storage: StorageClient,
        embedder: Embedder,
        clock: Clock,
        parsers: ParserRegistry | None = None,
        cleaner: TextCleaner | None = None,
        chunker: Chunker | None = None,
    ):
        self.session_factory = session_factory
        self.storage = storage
        self.embedder = embedder
        self.clock = clock
        self.parsers = parsers or ParserRegistry()
        self.cleaner = cleaner or TextCleaner()
        self.chunker = chunker or Chunker()

    async def run(self, material_id: UUID) -> None:
        try:
            await self._step_parse_and_chunk(material_id)
            await self._step_embed(material_id)
            async with session_scope(self.session_factory) as session:
                await MaterialRepository(session).set_status(material_id, "ready", 100)
        except Exception as exc:
            # Known problems keep their message; anything else gets a safe one.
            message = exc.message if isinstance(exc, AppError) else "Processing failed"
            logger.exception("Ingestion failed for material %s", material_id)
            async with session_scope(self.session_factory) as session:
                await MaterialRepository(session).set_status(material_id, "failed", error=message)

    async def _step_parse_and_chunk(self, material_id: UUID) -> None:
        async with session_scope(self.session_factory) as session:
            materials = MaterialRepository(session)
            material = await materials.get(material_id)
            if material is None:
                raise NotFound("Material not found")
            course = await CourseRepository(session).get(material.course_id)
            if course is None:
                raise NotFound("Course not found")
            await materials.set_status(material_id, "parsing", 0)

        content = await self.storage.download(material.storage_path)
        parser = self.parsers.get_parser(material.mime_type, material.file_name)
        doc = self.cleaner.clean(parser.parse(content, material.file_name))
        drafts = self.chunker.build_chunks(doc, course.name, material.file_name)

        async with session_scope(self.session_factory) as session:
            await ChunkRepository(session).bulk_upsert(material.course_id, material_id, drafts)
            materials = MaterialRepository(session)
            await materials.set_page_count(material_id, doc.page_count)
            await materials.set_status(material_id, "embedding", 0)

    async def _step_embed(self, material_id: UUID, report_progress: bool = True) -> None:
        """Embed only chunks still missing a vector, one batch per transaction,
        so an interrupted run continues where it stopped."""
        async with session_scope(self.session_factory) as session:
            total = await ChunkRepository(session).count_for_material(material_id)
        while True:
            async with session_scope(self.session_factory) as session:
                chunks = ChunkRepository(session)
                batch = await chunks.list_missing_embeddings(
                    material_id, self.embedder.model_name, EMBED_BATCH_SIZE
                )
                if not batch:
                    return
                vectors = await self.embedder.embed_documents([c.embedding_text for c in batch])
                await chunks.set_embeddings(
                    [(c.id, v) for c, v in zip(batch, vectors, strict=True)],
                    self.embedder.model_name,
                )
                if not report_progress:
                    continue
                remaining = await chunks.count_missing_embeddings(
                    material_id, self.embedder.model_name
                )
                done_pct = 100 * (total - remaining) // total if total else 100
                await MaterialRepository(session).set_status(material_id, "embedding", done_pct)

    async def reembed_stale(self) -> int:
        """Re-embed ready files whose vectors came from another embedding model
        (e.g. after switching from the fake embedder to Gemini). The files stay
        "ready" meanwhile; until a chunk is re-embedded, keyword search still
        finds it. Returns how many files were updated."""
        model = self.embedder.model_name
        async with session_scope(self.session_factory) as session:
            stale = await ChunkRepository(session).materials_needing_embedding(model)
        for material_id in stale:
            try:
                await self._step_embed(material_id, report_progress=False)
            except Exception:
                logger.exception("Re-embedding failed for material %s", material_id)
        return len(stale)

    async def resume_stuck(self, idle_for: timedelta = timedelta(minutes=5)) -> int:
        """Restart materials whose processing was interrupted (e.g. the server
        restarted mid-job). Returns how many were restarted."""
        async with session_scope(self.session_factory) as session:
            stuck = await MaterialRepository(session).list_stuck(self.clock.now() - idle_for)
        for material in stuck:
            await self.run(material.id)
        return len(stuck)
