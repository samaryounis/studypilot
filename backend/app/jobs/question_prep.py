"""Writes quiz questions ahead of time, so starting a quiz rarely waits for
the AI (a live call takes 5-15 seconds, more when the AI is busy).

After a file is processed, each part of it ("window": what fits one AI call)
gets a starter set of every question type. After a quiz, the parts it used are
topped up again for that student, so their next quiz has unseen questions
ready. Runs in the background; a failure only means a later quiz writes its
own questions, as before.
"""

import asyncio
import logging
from uuid import UUID

from fastapi import FastAPI

from app.ai.generators.question_generator import QuestionGenerator
from app.ai.prompt_registry import PromptRegistry
from app.core.errors import AIUnavailable
from app.core.types import ScoredChunk
from app.db.session import session_scope
from app.repositories.chunk_repo import ChunkRepository
from app.repositories.material_repo import MaterialRepository
from app.repositories.question_repo import QuestionRepository
from app.services import quiz_service
from app.services.quiz_service import slide_windows

logger = logging.getLogger(__name__)

# Ready per window: one AI call's worth (quiz_service.MAX_PER_CALL).
TARGET = {"mcq": 4, "true_false": 3, "multi": 3}

_running: set[UUID] = set()  # one preparation per file at a time


async def prepare_questions(
    app: FastAPI, material_ids: list[UUID], user_id: UUID | None = None
) -> None:
    """Top up every window of these files to TARGET (unseen by user_id, if
    given). Never raises: it is a background job."""
    if not app.state.settings.prepare_questions:
        return
    for material_id in material_ids:
        if material_id in _running:
            continue
        _running.add(material_id)
        try:
            await _prepare_file(app, material_id, user_id)
        except Exception:
            logger.exception("Could not prepare questions for material %s", material_id)
        finally:
            _running.discard(material_id)


async def prepare_section(
    app: FastAPI,
    material_id: UUID,
    page_from: int,
    page_to: int,
    counts: dict[str, int],
    user_id: UUID,
) -> None:
    """While the student reads a study session's section, write the questions
    its quiz needs that the bank lacks (unseen by her), so "I finished this
    section" rarely waits for the AI. Never raises: it is a background job."""
    if not app.state.settings.prepare_questions:
        return
    try:
        factory = app.state.session_factory
        async with session_scope(factory) as session:
            material = await MaterialRepository(session).get(material_id)
            if material is None or material.status != "ready":
                return
            chunks = await ChunkRepository(session).list_for_range(material_id, page_from, page_to)
            if not chunks:
                return
            chunk_ids = [c.id for c in chunks]
            have = await QuestionRepository(session).count_by_type(chunk_ids, user_id)
            existing = await QuestionRepository(session).existing_texts(chunk_ids)
        need = {t: k - have.get(t, 0) for t, k in counts.items() if have.get(t, 0) < k}
        if not need:
            return
        generator = QuestionGenerator(app.state.llm, PromptRegistry())
        sources = [ScoredChunk(chunk=c, file_name=material.file_name) for c in chunks]
        drafts = await _generate(generator, sources, need, existing)
        if drafts:
            async with session_scope(factory) as session:
                await QuestionRepository(session).insert_many(material.course_id, drafts)
    except Exception:
        logger.exception("Could not prepare a section's questions (material %s)", material_id)


async def _prepare_file(app: FastAPI, material_id: UUID, user_id: UUID | None) -> None:
    factory = app.state.session_factory
    async with session_scope(factory) as session:
        material = await MaterialRepository(session).get(material_id)
        if material is None or material.status != "ready":
            return
        chunks = await ChunkRepository(session).list_for_range(material_id)
    generator = QuestionGenerator(app.state.llm, PromptRegistry())

    for window in slide_windows(chunks):
        chunk_ids = [c.id for c in window]
        async with session_scope(factory) as session:
            have = await QuestionRepository(session).count_by_type(chunk_ids, user_id)
            existing = await QuestionRepository(session).existing_texts(chunk_ids)
        counts = {t: k - have.get(t, 0) for t, k in TARGET.items() if have.get(t, 0) < k}
        if not counts:
            continue
        sources = [ScoredChunk(chunk=c, file_name=material.file_name) for c in window]
        drafts = await _generate(generator, sources, counts, existing)
        if drafts:
            async with session_scope(factory) as session:
                await QuestionRepository(session).insert_many(material.course_id, drafts)


async def _generate(generator, sources, counts, existing):
    """One AI call, asked again after a short wait when the AI is busy."""
    for delay in (*quiz_service.RETRY_DELAYS, None):
        try:
            return await generator.generate(sources, counts, existing)
        except AIUnavailable:
            if delay is None:
                raise
            await asyncio.sleep(delay)
    return []
