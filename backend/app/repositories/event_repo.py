"""A student's events. Every query is limited to one student."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import or_, select

from app.db.models import Course, Event
from app.repositories.base import BaseRepository


class EventRepository(BaseRepository):
    async def add(self, event: Event) -> Event:
        self.session.add(event)
        await self.session.flush()
        return event

    async def get(self, event_id: UUID, user_id: UUID) -> Event | None:
        return await self._one_or_none(
            select(Event).where(Event.id == event_id, Event.user_id == user_id)
        )

    async def list_with_course(
        self,
        user_id: UUID,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
        course_id: UUID | None = None,
        include_done: bool = False,
        limit: int = 200,
    ) -> Sequence[tuple[Event, Course | None]]:
        """By date. Events of a deleted (archived) course are left out."""
        query = (
            select(Event, Course)
            .outerjoin(Course, Course.id == Event.course_id)
            .where(
                Event.user_id == user_id,
                or_(Event.course_id.is_(None), Course.archived_at.is_(None)),
            )
            .order_by(Event.starts_at, Event.created_at)
            .limit(limit)
        )
        if start is not None:
            query = query.where(Event.starts_at >= start)
        if end is not None:
            query = query.where(Event.starts_at < end)
        if course_id is not None:
            query = query.where(Event.course_id == course_id)
        if not include_done:
            query = query.where(Event.done_at.is_(None))
        return [(e, c) for e, c in (await self.session.execute(query)).all()]

    async def delete(self, event: Event) -> None:
        await self.session.delete(event)
        await self.session.flush()
