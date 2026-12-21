from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from app.db.models import SlideAnnotation
from app.repositories.base import BaseRepository


class NotesRepository(BaseRepository):
    async def for_file(self, user_id: UUID, material_id: UUID) -> list[SlideAnnotation]:
        rows = await self.session.execute(
            select(SlideAnnotation)
            .where(SlideAnnotation.user_id == user_id, SlideAnnotation.material_id == material_id)
            .order_by(SlideAnnotation.page)
        )
        return list(rows.scalars())

    async def save(
        self, user_id: UUID, material_id: UUID, page: int, data: dict, at: datetime
    ) -> None:
        """Replaces the slide's notes; nothing left deletes the row."""
        if not data.get("strokes") and not data.get("notes"):
            await self.session.execute(
                delete(SlideAnnotation).where(
                    SlideAnnotation.user_id == user_id,
                    SlideAnnotation.material_id == material_id,
                    SlideAnnotation.page == page,
                )
            )
            return
        statement = insert(SlideAnnotation).values(
            user_id=user_id, material_id=material_id, page=page, data=data, updated_at=at
        )
        await self.session.execute(
            statement.on_conflict_do_update(
                index_elements=["user_id", "material_id", "page"],
                set_={"data": statement.excluded.data, "updated_at": at},
            )
        )
