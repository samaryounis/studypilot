"""A student's to-do list. Every query is limited to one student."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import or_, select, update

from app.db.models import Course, Task
from app.repositories.base import BaseRepository


class TaskRepository(BaseRepository):
    async def add(self, task: Task) -> Task:
        self.session.add(task)
        await self.session.flush()
        return task

    async def get(self, task_id: UUID, user_id: UUID) -> Task | None:
        return await self._one_or_none(
            select(Task).where(Task.id == task_id, Task.user_id == user_id)
        )

    async def list_with_course(
        self,
        user_id: UUID,
        *,
        status: str = "open",
        course_id: UUID | None = None,
        limit: int = 200,
    ) -> Sequence[tuple[Task, Course | None]]:
        """Open tasks by due date (undated last); done ones newest first."""
        query = (
            select(Task, Course)
            .outerjoin(Course, Course.id == Task.course_id)
            .where(
                Task.user_id == user_id,
                or_(Task.course_id.is_(None), Course.archived_at.is_(None)),
            )
            .limit(limit)
        )
        if status == "open":
            query = query.where(Task.done_at.is_(None)).order_by(
                Task.due_at.asc().nulls_last(), Task.created_at
            )
        elif status == "done":
            query = query.where(Task.done_at.is_not(None)).order_by(Task.done_at.desc())
        else:
            query = query.order_by(Task.done_at.is_not(None), Task.due_at.asc().nulls_last())
        if course_id is not None:
            query = query.where(Task.course_id == course_id)
        return [(t, c) for t, c in (await self.session.execute(query)).all()]

    async def set_done(self, user_id: UUID, task_ids: Sequence[UUID], at: datetime | None) -> int:
        """Mark done (at = when) or open again (at = None). Returns how many changed."""
        query = update(Task).where(Task.user_id == user_id, Task.id.in_(task_ids))
        query = query.where(Task.done_at.is_(None) if at else Task.done_at.is_not(None))
        result = await self.session.execute(query.values(done_at=at))
        return result.rowcount

    async def delete(self, task: Task) -> None:
        await self.session.delete(task)
        await self.session.flush()
