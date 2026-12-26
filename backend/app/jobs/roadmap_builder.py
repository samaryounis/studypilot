"""Writes a file's roadmap topics (prompt P4) in the background: after the
file is processed, and when a roadmap is opened while a file still has none
(older files, or an earlier attempt when the AI was busy).

One AI call per file. A failure is retried on a later visit, not at once, so
a broken file cannot turn every page view into an AI call."""

import asyncio
import logging
import time
from uuid import UUID

from fastapi import FastAPI

from app.ai.generators.roadmap_generator import RoadmapGenerator
from app.ai.prompt_registry import PromptRegistry
from app.core.errors import AIUnavailable
from app.db.session import session_scope
from app.repositories.course_repo import CourseRepository
from app.repositories.material_repo import MaterialRepository
from app.repositories.topic_repo import TopicRepository
from app.services import quiz_service

logger = logging.getLogger(__name__)

RETRY_AFTER_SECONDS = 120

_running: set[UUID] = set()  # one build per file at a time
_queued: set[UUID] = set()  # asked for (a rebuild), not finished yet
_failed_at: dict[UUID, float] = {}


def queue(material_ids: list[UUID]) -> None:
    """Called when a rebuild is asked for, so the roadmap shows it is being
    rebuilt from the very next look, before the background job starts."""
    _queued.update(material_ids)


def any_building(material_ids) -> bool:
    return any(m in _running or m in _queued for m in material_ids)


def is_waiting(material_id: UUID) -> bool:
    """Being built now, or failed a moment ago (tried again later)."""
    failed = _failed_at.get(material_id)
    return material_id in _running or (
        failed is not None and time.monotonic() - failed < RETRY_AFTER_SECONDS
    )


async def build_roadmaps(app: FastAPI, material_ids: list[UUID], again: bool = False) -> None:
    """Never raises: it is a background job. again: the admin asked to
    rebuild, so a recent failure does not wait (one running build still does)."""
    for material_id in material_ids:
        if again:
            _failed_at.pop(material_id, None)
        if is_waiting(material_id):
            _queued.discard(material_id)
            continue
        _running.add(material_id)
        try:
            await _build_file(app, material_id)
            _failed_at.pop(material_id, None)
        except Exception:
            _failed_at[material_id] = time.monotonic()
            logger.exception("Could not build the roadmap for material %s", material_id)
        finally:
            _running.discard(material_id)
            _queued.discard(material_id)


async def _build_file(app: FastAPI, material_id: UUID) -> None:
    factory = app.state.session_factory
    async with session_scope(factory) as session:
        material = await MaterialRepository(session).get(material_id)
        if material is None or material.status != "ready" or material.deleted_at is not None:
            return
        course = await CourseRepository(session).get(material.course_id)
        outline = await TopicRepository(session).outline(material_id)
    if not outline:
        return
    generator = RoadmapGenerator(app.state.llm, PromptRegistry())
    draft = None
    for delay in (*quiz_service.RETRY_DELAYS, None):
        try:
            draft = await generator.generate(
                course.name if course else "",
                material.file_name,
                outline,
                course_id=material.course_id,
            )
            break
        except AIUnavailable:
            if delay is None:
                raise
            await asyncio.sleep(delay)
    if draft and draft.topics:
        async with session_scope(factory) as session:
            await TopicRepository(session).replace_for_material(
                material.course_id, material_id, draft.topics, draft.model, draft.prompt_version
            )
