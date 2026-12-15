"""Answer history: the raw material for scores (and later mastery and stats).
Separate from quizzes because attempts will also come from exams and reviews."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select

from app.core.types import GradeOutcome
from app.db.models import Attempt
from app.repositories.base import BaseRepository


class AttemptRepository(BaseRepository):
    async def add(
        self,
        *,
        user_id: UUID,
        question_id: UUID,
        outcome: GradeOutcome,
        quiz_item_id: UUID | None = None,
        answer_text: str | None = None,
        selected_index: int | None = None,
        time_spent_sec: int | None = None,
        context: str = "quiz",
    ) -> Attempt:
        attempt = Attempt(
            user_id=user_id,
            question_id=question_id,
            context=context,
            quiz_item_id=quiz_item_id,
            answer_text=answer_text,
            selected_index=selected_index,
            verdict=outcome.verdict,
            score=outcome.score,
            explanation=outcome.explanation,
            matched_key_points=outcome.matched_points,
            missing_key_points=outcome.missing_points,
            graded_by=outcome.graded_by,
            time_spent_sec=time_spent_sec,
        )
        self.session.add(attempt)
        await self.session.flush()
        await self.session.refresh(attempt)
        return attempt

    async def for_quiz_items(
        self, item_ids: Sequence[UUID], *, user_id: UUID
    ) -> dict[UUID, Attempt]:
        if not item_ids:
            return {}
        rows = await self.session.execute(
            select(Attempt).where(Attempt.quiz_item_id.in_(item_ids), Attempt.user_id == user_id)
        )
        return {a.quiz_item_id: a for a in rows.scalars()}
