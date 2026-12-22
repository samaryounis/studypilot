"""EventService: a student's dates (quizzes, deadlines, exams...) and the
reminders attached to them."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from app.core.clock import Clock
from app.core.errors import NotFound
from app.core.types import CurrentUser
from app.db.models import Course, Event, Reminder
from app.domain.reminders import upcoming_times
from app.repositories.course_repo import CourseRepository
from app.repositories.event_repo import EventRepository
from app.repositories.reminder_repo import ReminderRepository
from app.schemas.planner import EventIn, EventOut, EventUpdate, ReminderOut
from app.services.access_service import AccessService


def reminder_out(r: Reminder) -> ReminderOut:
    return ReminderOut(
        id=r.id, remind_at=r.remind_at, before_minutes=r.before_minutes, sent=r.sent_at is not None
    )


class EventService:
    def __init__(
        self,
        events: EventRepository,
        reminders: ReminderRepository,
        courses: CourseRepository,
        access: AccessService,
        clock: Clock,
    ):
        self.events = events
        self.reminders = reminders
        self.courses = courses
        self.access = access
        self.clock = clock

    async def list(
        self,
        user: CurrentUser,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
        course_id: UUID | None = None,
        include_done: bool = False,
    ) -> list[EventOut]:
        rows = await self.events.list_with_course(
            user.id, start=start, end=end, course_id=course_id, include_done=include_done
        )
        reminders = await self.reminders.for_targets(event_ids=[e.id for e, _ in rows])
        return [self._out(e, c, reminders.get(e.id, [])) for e, c in rows]

    async def create(self, user: CurrentUser, data: EventIn, source: str = "manual") -> EventOut:
        if data.course_id is not None:
            await self.access.get_access(user.id, data.course_id)
        event = await self.events.add(
            Event(
                user_id=user.id,
                course_id=data.course_id,
                title=data.title,
                event_type=data.type,
                starts_at=data.starts_at,
                all_day=data.all_day,
                notes=data.notes or None,
                source=source,
            )
        )
        specs = [(r.before_minutes, r.at) for r in data.reminders]
        await self.reminders.add_all(
            [
                Reminder(user_id=user.id, event_id=event.id, remind_at=at, before_minutes=before)
                for at, before in upcoming_times(event.starts_at, specs, self.clock.now())
            ]
        )
        return await self.get(user, event.id)

    async def get(self, user: CurrentUser, event_id: UUID) -> EventOut:
        event = await self._own(user, event_id)
        course = await self.courses.get(event.course_id) if event.course_id else None
        reminders = await self.reminders.for_targets(event_ids=[event.id])
        return self._out(event, course, reminders.get(event.id, []))

    async def update(self, user: CurrentUser, event_id: UUID, data: EventUpdate) -> EventOut:
        event = await self._own(user, event_id)
        sent = data.model_fields_set
        if "course_id" in sent and data.course_id is not None:
            await self.access.get_access(user.id, data.course_id)
        for field, column in (
            ("title", "title"),
            ("type", "event_type"),
            ("starts_at", "starts_at"),
            ("all_day", "all_day"),
        ):
            value = getattr(data, field)
            if field in sent and value is not None:
                setattr(event, column, value)
        if "course_id" in sent:
            event.course_id = data.course_id
        if "notes" in sent:
            event.notes = data.notes or None
        await self.events.session.flush()
        if "starts_at" in sent and data.starts_at is not None:
            await self.reminders.follow(
                event_id=event.id, target_at=event.starts_at, now=self.clock.now()
            )
        return await self.get(user, event.id)

    async def set_done(self, user: CurrentUser, event_id: UUID, done: bool) -> EventOut:
        event = await self._own(user, event_id)
        event.done_at = (event.done_at or self.clock.now()) if done else None
        await self.events.session.flush()
        return await self.get(user, event.id)

    async def delete(self, user: CurrentUser, event_id: UUID) -> None:
        await self.events.delete(await self._own(user, event_id))

    async def _own(self, user: CurrentUser, event_id: UUID) -> Event:
        event = await self.events.get(event_id, user.id)
        if event is None:
            raise NotFound("Event not found")
        return event

    @staticmethod
    def _out(event: Event, course: Course | None, reminders: Sequence[Reminder]) -> EventOut:
        return EventOut(
            id=event.id,
            title=event.title,
            type=event.event_type,
            starts_at=event.starts_at,
            all_day=event.all_day,
            course_id=event.course_id,
            course_name=course.name if course else None,
            course_color=course.color if course else None,
            notes=event.notes,
            done=event.done_at is not None,
            source=event.source,
            reminders=[reminder_out(r) for r in reminders],
        )
