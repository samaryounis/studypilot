from collections.abc import Iterable
from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, func, select, update

from app.db.models import Chunk, Course, Material
from app.repositories.base import BaseRepository

IN_PROGRESS = ("uploaded", "parsing", "embedding")


class MaterialRepository(BaseRepository):
    async def create(
        self,
        course_id: UUID,
        uploaded_by: UUID,
        file_name: str,
        storage_path: str,
        mime_type: str,
        size_bytes: int,
        sha256: str,
        kind: str,
    ) -> Material:
        material = Material(
            course_id=course_id,
            uploaded_by=uploaded_by,
            file_name=file_name,
            storage_path=storage_path,
            mime_type=mime_type,
            size_bytes=size_bytes,
            sha256=sha256,
            kind=kind,
        )
        self.session.add(material)
        await self.session.flush()
        await self.session.refresh(material)
        return material

    async def get(self, material_id: UUID) -> Material | None:
        return await self._one_or_none(
            select(Material).where(Material.id == material_id, Material.deleted_at.is_(None))
        )

    async def file_names(self, material_ids: Iterable[UUID]) -> dict[UUID, str]:
        ids = list(material_ids)
        if not ids:
            return {}
        rows = await self.session.execute(
            select(Material.id, Material.file_name).where(Material.id.in_(ids))
        )
        return {mid: name for mid, name in rows.all()}

    async def find_by_hash(self, course_id: UUID, sha256: str) -> Material | None:
        return await self._one_or_none(
            select(Material).where(
                Material.course_id == course_id,
                Material.sha256 == sha256,
                Material.deleted_at.is_(None),
            )
        )

    async def ready_ids(self) -> list[UUID]:
        """Every processed file of a course still in use, oldest first."""
        rows = await self.session.execute(
            select(Material.id)
            .join(Course, Course.id == Material.course_id)
            .where(
                Material.status == "ready",
                Material.deleted_at.is_(None),
                Course.archived_at.is_(None),
            )
            .order_by(Material.created_at)
        )
        return list(rows.scalars())

    async def list_for_course(self, course_id: UUID, status: str | None = None) -> list[Material]:
        query = select(Material).where(
            Material.course_id == course_id, Material.deleted_at.is_(None)
        )
        if status:
            query = query.where(Material.status == status)
        rows = await self.session.execute(query.order_by(Material.created_at))
        return list(rows.scalars())

    async def set_status(
        self,
        material_id: UUID,
        status: str,
        step_progress: int | None = None,
        error: str | None = None,
    ) -> None:
        """Narrow on purpose: the pipeline can only touch progress fields."""
        values: dict = {"status": status, "error_message": error, "updated_at": func.now()}
        if step_progress is not None:
            values["step_progress"] = step_progress
        await self.session.execute(
            update(Material).where(Material.id == material_id).values(**values)
        )

    async def set_view_path(self, material_id: UUID, path: str) -> None:
        material = await self.get(material_id)
        if material is not None:
            material.view_path = path
            await self.session.flush()

    async def soft_delete(self, material_id: UUID) -> None:
        """Hide the material everywhere (get, lists, search) and free its chunks.
        The row stays so quizzes that used it keep their history."""
        await self.session.execute(
            update(Material).where(Material.id == material_id).values(deleted_at=func.now())
        )
        await self.session.execute(delete(Chunk).where(Chunk.material_id == material_id))

    async def set_page_count(self, material_id: UUID, page_count: int) -> None:
        await self.session.execute(
            update(Material).where(Material.id == material_id).values(page_count=page_count)
        )

    async def list_stuck(self, older_than: datetime) -> list[Material]:
        """Jobs interrupted by a restart: still in progress, not touched recently."""
        rows = await self.session.execute(
            select(Material).where(
                Material.status.in_(IN_PROGRESS),
                Material.updated_at < older_than,
                Material.deleted_at.is_(None),
            )
        )
        return list(rows.scalars())
