"""Quizzes: a set of questions served to one student. Every read is scoped
to the student (personal data rule)."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select, update

from app.db.models import Question, Quiz, QuizItem
from app.repositories.base import BaseRepository


class QuizRepository(BaseRepository):
    async def create(
        self,
        *,
        user_id: UUID,
        course_id: UUID,
        material_id: UUID | None,
        material_ids: Sequence[UUID] = (),
        page_from: int | None,
        page_to: int | None,
        question_ids: Sequence[UUID],
        source: str = "adhoc",
        time_limit_sec: int | None = None,
        deadline_at: datetime | None = None,
        started_at: datetime | None = None,
    ) -> Quiz:
        quiz = Quiz(
            source=source,
            time_limit_sec=time_limit_sec,
            deadline_at=deadline_at,
            user_id=user_id,
            course_id=course_id,
            material_id=material_id,
            material_ids=list(material_ids) or ([material_id] if material_id else []),
            page_from=page_from,
            page_to=page_to,
        )
        if started_at is not None:
            quiz.started_at = started_at
        self.session.add(quiz)
        await self.session.flush()
        self.session.add_all(
            QuizItem(quiz_id=quiz.id, question_id=qid, position=i)
            for i, qid in enumerate(question_ids, start=1)
        )
        await self.session.flush()
        await self.session.refresh(quiz)
        return quiz

    async def get(self, quiz_id: UUID, *, user_id: UUID) -> Quiz | None:
        return await self._one_or_none(
            select(Quiz).where(Quiz.id == quiz_id, Quiz.user_id == user_id)
        )

    async def items(self, quiz_id: UUID) -> list[tuple[QuizItem, Question]]:
        """Items in order with their questions. Callers load the quiz with
        get(..., user_id=...) first, which is the ownership check."""
        rows = await self.session.execute(
            select(QuizItem, Question)
            .join(Question, Question.id == QuizItem.question_id)
            .where(QuizItem.quiz_id == quiz_id)
            .order_by(QuizItem.position)
        )
        return [(item, question) for item, question in rows.all()]

    async def mark_item_answered(self, item_id: UUID) -> bool:
        """Pending -> answered. False if it was already answered, so the same
        item can never be graded twice (even by two requests at once)."""
        result = await self.session.execute(
            update(QuizItem)
            .where(QuizItem.id == item_id, QuizItem.status == "pending")
            .values(status="answered")
        )
        return result.rowcount == 1

    async def set_deadline(self, quiz_id: UUID, deadline_at: datetime) -> None:
        await self.session.execute(
            update(Quiz).where(Quiz.id == quiz_id).values(deadline_at=deadline_at)
        )

    async def finish(self, quiz_id: UUID, score: float, at: datetime) -> None:
        await self.session.execute(
            update(Quiz)
            .where(Quiz.id == quiz_id)
            .values(status="finished", score=score, finished_at=at)
        )

    async def started_since(self, user_id: UUID, since: datetime) -> int:
        """How many quizzes the student started since a moment."""
        return await self.session.scalar(
            select(func.count())
            .select_from(Quiz)
            .where(Quiz.user_id == user_id, Quiz.started_at >= since)
        )
