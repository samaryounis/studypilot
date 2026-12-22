"""NotificationService (L1): the only way anything puts an item in the bell,
so they all look alike."""

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from app.core.clock import Clock
from app.core.errors import NotFound
from app.db.models import Notification
from app.repositories.notification_repo import NotificationRepository
from app.schemas.planner import NotificationCountOut, NotificationOut

SHOWN = 30


@dataclass(frozen=True)
class NewNotification:
    user_id: UUID
    kind: str
    title: str
    body: str | None = None
    link: str | None = None


class NotificationService:
    def __init__(self, notifications: NotificationRepository, clock: Clock):
        self.notifications = notifications
        self.clock = clock

    async def notify(self, items: Sequence[NewNotification]) -> None:
        await self.notifications.add_all(
            [
                Notification(
                    user_id=n.user_id,
                    kind=n.kind,
                    title=n.title[:200],
                    body=n.body,
                    link=n.link,
                )
                for n in items
            ]
        )

    async def list(self, user_id: UUID, unread_only: bool = False) -> list[NotificationOut]:
        rows = await self.notifications.list(user_id, unread_only=unread_only, limit=SHOWN)
        return [
            NotificationOut(
                id=n.id,
                kind=n.kind,
                title=n.title,
                body=n.body,
                link=n.link,
                read=n.read_at is not None,
                created_at=n.created_at,
            )
            for n in rows
        ]

    async def unread_count(self, user_id: UUID) -> NotificationCountOut:
        return NotificationCountOut(unread=await self.notifications.count_unread(user_id))

    async def mark_read(self, user_id: UUID, notification_id: UUID) -> None:
        if await self.notifications.get(notification_id, user_id) is None:
            raise NotFound("Notification not found")
        await self.notifications.mark_read(user_id, self.clock.now(), notification_id)

    async def mark_all_read(self, user_id: UUID) -> None:
        await self.notifications.mark_read(user_id, self.clock.now(), None)
