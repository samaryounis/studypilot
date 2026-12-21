"""Makes the PDF that shows a PowerPoint file's real slides, in the
background: after the file is processed, and when its slides are opened
before that was done (files from before this existed). A failure is tried
again later, not at once: converting is heavy."""

import logging
import time
from uuid import UUID

from fastapi import FastAPI

from app.db.session import session_scope
from app.ingestion.slide_converter import pptx_to_pdf
from app.ingestion.validators import PDF_MIME
from app.repositories.material_repo import MaterialRepository

logger = logging.getLogger(__name__)

RETRY_AFTER_SECONDS = 600

_running: set[UUID] = set()
_failed_at: dict[UUID, float] = {}


def view_path_for(storage_path: str) -> str:
    return f"{storage_path}.view.pdf"


def is_running(material_id: UUID) -> bool:
    return material_id in _running


def failed_recently(material_id: UUID) -> bool:
    failed = _failed_at.get(material_id)
    return failed is not None and time.monotonic() - failed < RETRY_AFTER_SECONDS


async def prepare_views(app: FastAPI, material_ids: list[UUID]) -> None:
    """Never raises: it is a background job."""
    if not app.state.settings.make_slide_views:
        return
    for material_id in material_ids:
        if is_running(material_id) or failed_recently(material_id):
            continue
        _running.add(material_id)
        try:
            await _prepare(app, material_id)
            _failed_at.pop(material_id, None)
        except Exception:
            _failed_at[material_id] = time.monotonic()
            logger.exception("Could not make the slide view for material %s", material_id)
        finally:
            _running.discard(material_id)


async def _prepare(app: FastAPI, material_id: UUID) -> None:
    factory = app.state.session_factory
    async with session_scope(factory) as session:
        material = await MaterialRepository(session).get(material_id)
    if (
        material is None
        or material.deleted_at is not None
        or material.mime_type == PDF_MIME
        or material.view_path
    ):
        return
    storage = app.state.storage
    pdf = await pptx_to_pdf(await storage.download(material.storage_path))
    path = view_path_for(material.storage_path)
    await storage.upload(path, pdf, PDF_MIME)
    async with session_scope(factory) as session:
        await MaterialRepository(session).set_view_path(material_id, path)
