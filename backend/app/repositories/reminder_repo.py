"""Reminders. Most queries are one student's; pending() and mark_sent() are
for the delivery loop, which works across everyone."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, case, delete, func, select, text, update

from app.db.models import Event, Profile, Reminder, Task
from app.repositories.base import BaseRepository


@dataclass(frozen=True)
class DueReminder:
    reminder: Reminder
    timezone: str
    event: Event | None
    task: Task | None


class ReminderRepository(BaseRepository):
    async def add_all(self, reminders: Sequence[Reminder]) -> None:
        self.session.add_all(reminders)
        await self.session.flush()

    async def get(self, reminder_id: UUID, user_id: UUID) -> Reminder | None:
        return await self._one_or_none(
            select(Reminder).where(Reminder.id == reminder_id, Reminder.user_id == user_id)
        )

    async def for_targets(
        self, *, event_ids: Sequence[UUID] = (), task_ids: Sequence[UUID] = ()
    ) -> dict[UUID, list[Reminder]]:
        """Reminders by the event or task they belong to, soonest first."""
        if not event_ids and not task_ids:
            return {}
        rows = await self.session.scalars(
            select(Reminder)
            .where(Reminder.event_id.in_(event_ids) | Reminder.task_id.in_(task_ids))
            .order_by(Reminder.remind_at)
        )
        found: dict[UUID, list[Reminder]] = {}
        for r in rows:
            found.setdefault(r.event_id or r.task_id, []).append(r)
        return found

    async def count_for(self, *, event_id: UUID | None = None, task_id: UUID | None = None) -> int:
        column = Reminder.event_id if event_id else Reminder.task_id
        query = select(func.count()).where(column == (event_id or task_id))
        return (await self.session.execute(query)).scalar_one()

    async def follow(
        self,
        *,
        event_id: UUID | None = None,
        task_id: UUID | None = None,
        target_at: datetime | None,
        now: datetime,
    ) -> None:
        """The event or task moved: "N minutes before" reminders move with it
        (and can fire again if they now lie ahead). With no time left (a task
        lost its due date) they are deleted."""
        column = Reminder.event_id if event_id else Reminder.task_id
        relative = and_(column == (event_id or task_id), Reminder.before_minutes.is_not(None))
        if target_at is None:
            await self.session.execute(delete(Reminder).where(relative))
            return
        new_at = target_at - Reminder.before_minutes * text("interval '1 minute'")
        await self.session.execute(
            update(Reminder)
            .where(relative)
            .values(
                remind_at=new_at,
                sent_at=case((new_at > now, None), else_=Reminder.sent_at),
            )
        )

    async def pending(self, now: datetime, limit: int = 200) -> list[DueReminder]:
        """Unsent reminders whose time has come, locked so that two servers
        never send the same one."""
        query = (
            select(Reminder, Profile.timezone, Event, Task)
            .join(Profile, Profile.id == Reminder.user_id)
            .outerjoin(Event, Event.id == Reminder.event_id)
            .outerjoin(Task, Task.id == Reminder.task_id)
            .where(Reminder.sent_at.is_(None), Reminder.remind_at <= now)
            .order_by(Reminder.remind_at)
            .limit(limit)
            .with_for_update(of=Reminder, skip_locked=True)
        )
        return [DueReminder(*row) for row in (await self.session.execute(query)).all()]

    async def mark_sent(self, reminder_ids: Sequence[UUID], at: datetime) -> None:
        if reminder_ids:
            await self.session.execute(
                update(Reminder).where(Reminder.id.in_(reminder_ids)).values(sent_at=at)
            )

    async def delete(self, reminder: Reminder) -> None:
        await self.session.delete(reminder)
        await self.session.flush()
