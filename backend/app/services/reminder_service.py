"""ReminderService: adding and removing reminders, and sending the ones that
are due as notifications (the background loop calls deliver_due)."""

from datetime import timedelta
from uuid import UUID

from app.core.clock import Clock
from app.core.errors import NotFound, ValidationFailed
from app.core.types import CurrentUser
from app.db.models import Reminder
from app.domain.reminders import reminder_time
from app.domain.time_windows import due_label
from app.repositories.event_repo import EventRepository
from app.repositories.reminder_repo import DueReminder, ReminderRepository
from app.repositories.task_repo import TaskRepository
from app.schemas.planner import MAX_REMINDERS, ReminderIn, ReminderOut
from app.services.event_service import reminder_out
from app.services.notification_service import NewNotification, NotificationService

EVENT_WORD = {
    "quiz": "Quiz",
    "project": "Project",
    "assignment": "Assignment",
    "deadline": "Deadline",
    "exam": "Exam",
    "other": "Event",
}
# A reminder found long after its event (the server was down) is dropped.
TOO_LATE = timedelta(hours=12)


class ReminderService:
    def __init__(
        self,
        reminders: ReminderRepository,
        events: EventRepository,
        tasks: TaskRepository,
        notifications: NotificationService,
        clock: Clock,
    ):
        self.reminders = reminders
        self.events = events
        self.tasks = tasks
        self.notifications = notifications
        self.clock = clock

    async def add(self, user: CurrentUser, data: ReminderIn) -> ReminderOut:
        if data.event_id is not None:
            event = await self.events.get(data.event_id, user.id)
            if event is None:
                raise NotFound("Event not found")
            target_at = event.starts_at
        else:
            task = await self.tasks.get(data.task_id, user.id)
            if task is None:
                raise NotFound("Task not found")
            target_at = task.due_at
        when = reminder_time(target_at, data.before_minutes, data.at)
        if when is None:
            raise ValidationFailed("Give this task a due date first, or pick a time.")
        if when <= self.clock.now():
            raise ValidationFailed("That time has already passed.")
        count = await self.reminders.count_for(event_id=data.event_id, task_id=data.task_id)
        if count >= MAX_REMINDERS:
            raise ValidationFailed(f"At most {MAX_REMINDERS} reminders each.")
        reminder = Reminder(
            user_id=user.id,
            event_id=data.event_id,
            task_id=data.task_id,
            remind_at=when,
            before_minutes=data.before_minutes,
        )
        await self.reminders.add_all([reminder])
        return reminder_out(reminder)

    async def delete(self, user: CurrentUser, reminder_id: UUID) -> None:
        reminder = await self.reminders.get(reminder_id, user.id)
        if reminder is None:
            raise NotFound("Reminder not found")
        await self.reminders.delete(reminder)

    async def deliver_due(self) -> int:
        """Turns due reminders into notifications. Returns how many were sent.
        Reminders of things already done, or long past, are closed silently."""
        now = self.clock.now()
        due = await self.reminders.pending(now)
        notes = [n for d in due if (n := self._notification(d, now)) is not None]
        await self.notifications.notify(notes)
        await self.reminders.mark_sent([d.reminder.id for d in due], now)
        return len(notes)

    @staticmethod
    def _notification(due: DueReminder, now) -> NewNotification | None:
        if due.event is not None:
            item, target_at = due.event, due.event.starts_at
            title = f"{EVENT_WORD.get(due.event.event_type, 'Event')}: {item.title}"
        elif due.task is not None:
            item, target_at = due.task, due.task.due_at
            title = f"To do: {item.title}"
        else:
            return None
        if item.done_at is not None:
            return None
        if target_at is not None and target_at < now - TOO_LATE:
            return None
        body = due_label(target_at, now, due.timezone, item.all_day) if target_at else None
        return NewNotification(
            user_id=due.reminder.user_id, kind="reminder", title=title, body=body, link="/planner"
        )
