"""MaterialService: uploading and reading course files (L3)."""

import logging
from collections.abc import Sequence
from pathlib import PurePath
from uuid import UUID

from app.core.clock import Clock
from app.core.errors import Conflict, NotFound
from app.db.models import Material
from app.ingestion.storage import StorageClient
from app.ingestion.validators import PDF_MIME, FileValidator
from app.repositories.chunk_repo import ChunkRepository
from app.repositories.material_repo import MaterialRepository
from app.repositories.notes_repo import NotesRepository
from app.schemas.materials import (
    MaterialOut,
    MaterialStatusOut,
    MaterialUploadedOut,
    PageChunkOut,
    PageContentOut,
)
from app.schemas.notes import SlideNotesIn, SlideNotesOut
from app.services.access_service import AccessService

logger = logging.getLogger(__name__)

# While the pipeline works on a file, deleting or retrying it would race with it.
BUSY_STATUSES = ("parsing", "embedding")


class MaterialService:
    def __init__(
        self,
        materials: MaterialRepository,
        chunks: ChunkRepository,
        access: AccessService,
        storage: StorageClient,
        max_upload_bytes: int,
        notes: NotesRepository,
        clock: Clock,
        validator: FileValidator | None = None,
    ):
        self.notes = notes
        self.clock = clock
        self.materials = materials
        self.chunks = chunks
        self.access = access
        self.storage = storage
        self.max_upload_bytes = max_upload_bytes
        self.validator = validator or FileValidator()

    async def upload(
        self, user_id: UUID, course_id: UUID, file_name: str, content: bytes, kind: str
    ) -> MaterialUploadedOut:
        """Check, store, record. The router then schedules ingestion."""
        await self.access.require_admin(user_id, course_id)
        mime = self.validator.validate(file_name, content, self.max_upload_bytes)
        sha256 = self.validator.sha256(content)
        existing = await self.materials.find_by_hash(course_id, sha256)
        if existing is not None:
            raise Conflict(
                f"This file was already uploaded as {existing.file_name}",
                details={"material_id": str(existing.id)},
            )
        safe_name = self.validator.safe_filename(file_name)
        storage_path = f"{course_id}/{sha256}{PurePath(safe_name).suffix.lower()}"
        await self.storage.upload(storage_path, content, mime)
        material = await self.materials.create(
            course_id=course_id,
            uploaded_by=user_id,
            file_name=safe_name,
            storage_path=storage_path,
            mime_type=mime,
            size_bytes=len(content),
            sha256=sha256,
            kind=kind,
        )
        return MaterialUploadedOut(material_id=material.id, status=material.status)

    async def list(
        self, user_id: UUID, course_id: UUID, status: str | None = None
    ) -> list[MaterialOut]:
        await self.access.get_access(user_id, course_id)
        rows = await self.materials.list_for_course(course_id, status)
        return [MaterialOut.model_validate(m) for m in rows]

    async def retry(self, user_id: UUID, material_id: UUID) -> MaterialUploadedOut:
        """Queue a failed file for processing again. The router schedules the run.
        Needed because re-uploading the same file is refused as a duplicate."""
        material = await self._load_accessible(user_id, material_id)
        await self.access.require_admin(user_id, material.course_id)
        if material.status != "failed":
            raise Conflict("Only a file that failed can be retried")
        await self.materials.set_status(material_id, "uploaded", 0)
        return MaterialUploadedOut(material_id=material_id, status="uploaded")

    async def delete(self, user_id: UUID, material_id: UUID) -> None:
        """Remove a file from the course: hidden from lists and search, chunks
        and the stored file deleted. Its hash is free again for a re-upload."""
        material = await self._load_accessible(user_id, material_id)
        await self.access.require_admin(user_id, material.course_id)
        if material.status in BUSY_STATUSES:
            raise Conflict("This file is still being processed. Try again in a minute.")
        await self.materials.soft_delete(material_id)
        for path in filter(None, (material.storage_path, material.view_path)):
            try:
                await self.storage.delete(path)
            except Exception:  # the row is gone; a leftover file only costs space
                logger.exception("Could not delete stored file %s", path)

    async def get_status(self, user_id: UUID, material_id: UUID) -> MaterialStatusOut:
        material = await self._load_accessible(user_id, material_id)
        return MaterialStatusOut(
            status=material.status,
            progress_pct=material.step_progress,
            error_message=material.error_message,
        )

    async def get_page(self, user_id: UUID, material_id: UUID, page: int) -> PageContentOut:
        material = await self._load_accessible(user_id, material_id)
        if material.page_count is None or not 1 <= page <= material.page_count:
            raise NotFound("Page not found")
        chunks = await self.chunks.get_page(material_id, page)
        return PageContentOut(
            material_id=material_id,
            page=page,
            title=next((c.title for c in chunks if c.title), None),
            chunks=[
                PageChunkOut(chunk_id=c.id, source_kind=c.source_kind, text=c.text) for c in chunks
            ],
            prev=page - 1 if page > 1 else None,
            next=page + 1 if page < material.page_count else None,
        )

    # The real slides, and the student's own notes on them.

    async def viewable(self, user_id: UUID, material_id: UUID) -> Material:
        return await self._load_accessible(user_id, material_id)

    @staticmethod
    def view_file_path(material: Material) -> str | None:
        """The PDF that shows the slides: the upload itself, or one made from
        a PowerPoint file (None until it is made)."""
        if material.status != "ready":
            return None
        return material.storage_path if material.mime_type == PDF_MIME else material.view_path

    async def view_file(self, user_id: UUID, material_id: UUID) -> bytes:
        material = await self._load_accessible(user_id, material_id)
        path = self.view_file_path(material)
        if path is None:
            raise NotFound("The slides are not ready to show yet")
        return await self.storage.download(path)

    async def get_notes(self, user_id: UUID, material_id: UUID) -> Sequence[SlideNotesOut]:
        await self._load_accessible(user_id, material_id)
        rows = await self.notes.for_file(user_id, material_id)
        return [SlideNotesOut.model_validate({**r.data, "page": r.page}) for r in rows]

    async def save_notes(
        self, user_id: UUID, material_id: UUID, page: int, body: SlideNotesIn
    ) -> None:
        material = await self._load_accessible(user_id, material_id)
        if material.page_count is None or not 1 <= page <= material.page_count:
            raise NotFound("Page not found")
        await self.notes.save(user_id, material_id, page, body.model_dump(), self.clock.now())

    async def _load_accessible(self, user_id: UUID, material_id: UUID) -> Material:
        """Load once and verify membership, for every method above."""
        material = await self.materials.get(material_id)
        if material is None:
            raise NotFound("Material not found")
        await self.access.get_access(user_id, material.course_id)
        return material
