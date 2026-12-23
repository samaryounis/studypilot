"""Mock exams. Every read is scoped to the student (personal data), except
the minute loop's search for exams whose time is up."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select

from app.db.models import Exam, ExamItem
from app.repositories.base import BaseRepository


class ExamRepository(BaseRepository):
    async def create(self, exam: Exam, items: Sequence[ExamItem]) -> Exam:
        self.session.add(exam)
        await self.session.flush()
        for item in items:
            item.exam_id = exam.id
        self.session.add_all(items)
        await self.session.flush()
        return exam

    async def get(self, exam_id: UUID, *, user_id: UUID, lock: bool = False) -> Exam | None:
        """lock: hold the row until the transaction ends, so two submits (two
        tabs, or the timer and the minute loop) grade it only once."""
        query = select(Exam).where(Exam.id == exam_id, Exam.user_id == user_id)
        if lock:  # and read it again: another request may have just changed it
            query = query.with_for_update().execution_options(populate_existing=True)
        return await self._one_or_none(query)

    async def items(self, exam_id: UUID) -> list[ExamItem]:
        """In order. Callers load the exam with get(..., user_id=...) first,
        which is the ownership check."""
        rows = await self.session.execute(
            select(ExamItem).where(ExamItem.exam_id == exam_id).order_by(ExamItem.position)
        )
        return list(rows.scalars())

    async def item(self, exam_id: UUID, item_id: UUID) -> ExamItem | None:
        return await self._one_or_none(
            select(ExamItem).where(ExamItem.id == item_id, ExamItem.exam_id == exam_id)
        )

    async def list_for_user(
        self, user_id: UUID, course_id: UUID | None = None, limit: int = 50
    ) -> list[Exam]:
        """The newest first."""
        query = select(Exam).where(Exam.user_id == user_id)
        if course_id is not None:
            query = query.where(Exam.course_id == course_id)
        rows = await self.session.execute(query.order_by(Exam.started_at.desc()).limit(limit))
        return list(rows.scalars())

    async def answered_counts(self, exam_ids: Sequence[UUID]) -> dict[UUID, tuple[int, int]]:
        """Per exam: (questions, answered)."""
        if not exam_ids:
            return {}
        answered = func.count(ExamItem.selected_index) + func.count(ExamItem.selected_indexes)
        rows = await self.session.execute(
            select(ExamItem.exam_id, func.count(), answered)
            .where(ExamItem.exam_id.in_(exam_ids))
            .group_by(ExamItem.exam_id)
        )
        return {exam_id: (total, done) for exam_id, total, done in rows.all()}

    async def running(self, user_id: UUID, course_id: UUID, since: datetime) -> Exam | None:
        """The student's exam on this course that is still open: not
        submitted, and ending after since (now minus the grace period)."""
        return await self._one_or_none(
            select(Exam)
            .where(
                Exam.user_id == user_id,
                Exam.course_id == course_id,
                Exam.status == "in_progress",
                Exam.ends_at > since,
            )
            .order_by(Exam.started_at.desc())
            .limit(1)
        )

    async def overdue(self, before: datetime, limit: int = 50) -> list[Exam]:
        """System-level: running exams that ended before this moment (the
        grace period already counted in). Locked and skipped if another
        server is grading them right now."""
        rows = await self.session.execute(
            select(Exam)
            .where(Exam.status == "in_progress", Exam.ends_at < before)
            .order_by(Exam.ends_at)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        return list(rows.scalars())

    async def started_since(self, user_id: UUID, since: datetime) -> int:
        return await self.session.scalar(
            select(func.count())
            .select_from(Exam)
            .where(Exam.user_id == user_id, Exam.started_at >= since)
        )

    async def flush(self) -> None:
        await self.session.flush()
