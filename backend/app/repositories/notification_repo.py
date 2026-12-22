"""The bell: one student's notifications."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select, update

from app.db.models import Notification
from app.repositories.base import BaseRepository


class NotificationRepository(BaseRepository):
    async def add_all(self, notifications: Sequence[Notification]) -> None:
        self.session.add_all(notifications)
        await self.session.flush()

    async def get(self, notification_id: UUID, user_id: UUID) -> Notification | None:
        return await self._one_or_none(
            select(Notification).where(
                Notification.id == notification_id, Notification.user_id == user_id
            )
        )

    async def list(self, user_id: UUID, *, unread_only: bool, limit: int) -> Sequence[Notification]:
        query = (
            select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(Notification.created_at.desc())
            .limit(limit)
        )
        if unread_only:
            query = query.where(Notification.read_at.is_(None))
        return (await self.session.scalars(query)).all()

    async def count_unread(self, user_id: UUID) -> int:
        query = select(func.count()).where(
            Notification.user_id == user_id, Notification.read_at.is_(None)
        )
        return (await self.session.execute(query)).scalar_one()

    async def mark_read(self, user_id: UUID, at: datetime, notification_id: UUID | None) -> int:
        """One notification, or all of them (notification_id None)."""
        query = update(Notification).where(
            Notification.user_id == user_id, Notification.read_at.is_(None)
        )
        if notification_id is not None:
            query = query.where(Notification.id == notification_id)
        return (await self.session.execute(query.values(read_at=at))).rowcount
