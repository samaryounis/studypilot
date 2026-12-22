"""TaskService: a student's to-do list and the reminders attached to it."""

from collections.abc import Sequence
from uuid import UUID

from app.core.clock import Clock
from app.core.errors import NotFound
from app.core.types import CurrentUser
from app.db.models import Course, Reminder, Task
from app.domain.reminders import upcoming_times
from app.repositories.course_repo import CourseRepository
from app.repositories.reminder_repo import ReminderRepository
from app.repositories.task_repo import TaskRepository
from app.schemas.planner import TaskIn, TaskOut, TasksDoneOut, TaskUpdate
from app.services.access_service import AccessService
from app.services.event_service import reminder_out


class TaskService:
    def __init__(
        self,
        tasks: TaskRepository,
        reminders: ReminderRepository,
        courses: CourseRepository,
        access: AccessService,
        clock: Clock,
    ):
        self.tasks = tasks
        self.reminders = reminders
        self.courses = courses
        self.access = access
        self.clock = clock

    async def list(
        self, user: CurrentUser, *, status: str = "open", course_id: UUID | None = None
    ) -> list[TaskOut]:
        rows = await self.tasks.list_with_course(user.id, status=status, course_id=course_id)
        reminders = await self.reminders.for_targets(task_ids=[t.id for t, _ in rows])
        return [self._out(t, c, reminders.get(t.id, [])) for t, c in rows]

    async def create(self, user: CurrentUser, data: TaskIn, source: str = "manual") -> TaskOut:
        if data.course_id is not None:
            await self.access.get_access(user.id, data.course_id)
        task = await self.tasks.add(
            Task(
                user_id=user.id,
                course_id=data.course_id,
                title=data.title,
                notes=data.notes or None,
                due_at=data.due_at,
                all_day=data.all_day,
                source=source,
            )
        )
        specs = [(r.before_minutes, r.at) for r in data.reminders]
        await self.reminders.add_all(
            [
                Reminder(user_id=user.id, task_id=task.id, remind_at=at, before_minutes=before)
                for at, before in upcoming_times(task.due_at, specs, self.clock.now())
            ]
        )
        return await self.get(user, task.id)

    async def get(self, user: CurrentUser, task_id: UUID) -> TaskOut:
        task = await self._own(user, task_id)
        course = await self.courses.get(task.course_id) if task.course_id else None
        reminders = await self.reminders.for_targets(task_ids=[task.id])
        return self._out(task, course, reminders.get(task.id, []))

    async def update(self, user: CurrentUser, task_id: UUID, data: TaskUpdate) -> TaskOut:
        task = await self._own(user, task_id)
        sent = data.model_fields_set
        if "course_id" in sent and data.course_id is not None:
            await self.access.get_access(user.id, data.course_id)
        if "title" in sent and data.title is not None:
            task.title = data.title
        if "all_day" in sent and data.all_day is not None:
            task.all_day = data.all_day
        if "notes" in sent:
            task.notes = data.notes or None
        if "course_id" in sent:
            task.course_id = data.course_id
        if "due_at" in sent:
            task.due_at = data.due_at
        await self.tasks.session.flush()
        if "due_at" in sent:
            await self.reminders.follow(
                task_id=task.id, target_at=task.due_at, now=self.clock.now()
            )
        return await self.get(user, task.id)

    async def set_done(
        self, user: CurrentUser, task_ids: Sequence[UUID], done: bool
    ) -> TasksDoneOut:
        at = self.clock.now() if done else None
        return TasksDoneOut(changed=await self.tasks.set_done(user.id, task_ids, at))

    async def delete(self, user: CurrentUser, task_id: UUID) -> None:
        await self.tasks.delete(await self._own(user, task_id))

    async def _own(self, user: CurrentUser, task_id: UUID) -> Task:
        task = await self.tasks.get(task_id, user.id)
        if task is None:
            raise NotFound("Task not found")
        return task

    @staticmethod
    def _out(task: Task, course: Course | None, reminders: Sequence[Reminder]) -> TaskOut:
        return TaskOut(
            id=task.id,
            title=task.title,
            notes=task.notes,
            due_at=task.due_at,
            all_day=task.all_day,
            course_id=task.course_id,
            course_name=course.name if course else None,
            course_color=course.color if course else None,
            done=task.done_at is not None,
            source=task.source,
            reminders=[reminder_out(r) for r in reminders],
        )
