"""Answer history: the raw material for scores (and later mastery and stats).
Separate from quizzes because attempts will also come from exams and reviews."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on

from app.core.types import GradeOutcome
from app.db.models import Attempt, Chunk, Material, Question
from app.repositories.base import BaseRepository


@dataclass(frozen=True)
class LatestAnswer:
    """The student's most recent answer to one question, with its source slide."""

    question_id: UUID
    score: float
    verdict: str
    answered_at: datetime
    question_active: bool
    chunk_id: UUID | None
    material_id: UUID | None
    page: int | None
    slide_title: str | None
    section_title: str | None  # the nearest title before it, for untitled slides
    file_name: str | None  # None when the file was deleted


class AttemptRepository(BaseRepository):
    async def add(
        self,
        *,
        user_id: UUID,
        question_id: UUID,
        outcome: GradeOutcome,
        quiz_item_id: UUID | None = None,
        exam_item_id: UUID | None = None,
        answer_text: str | None = None,
        selected_index: int | None = None,
        selected_indexes: list[int] | None = None,
        time_spent_sec: int | None = None,
        context: str = "quiz",
        answered_at: datetime | None = None,
    ) -> Attempt:
        attempt = Attempt(
            user_id=user_id,
            question_id=question_id,
            context=context,
            quiz_item_id=quiz_item_id,
            exam_item_id=exam_item_id,
            answer_text=answer_text,
            selected_index=selected_index,
            selected_indexes=selected_indexes,
            verdict=outcome.verdict,
            score=outcome.score,
            explanation=outcome.explanation,
            matched_key_points=outcome.matched_points,
            missing_key_points=outcome.missing_points,
            graded_by=outcome.graded_by,
            time_spent_sec=time_spent_sec,
        )
        if answered_at is not None:
            attempt.created_at = answered_at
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

    async def latest_per_question(
        self, user_id: UUID, course_id: UUID, *, before: datetime | None = None
    ) -> list[LatestAnswer]:
        """One row per question of the course the student has answered: the
        newest answer (before a moment, if given)."""
        query = (
            select(
                Attempt.question_id,
                Attempt.score,
                Attempt.verdict,
                Attempt.created_at,
                Question.status,
                Question.chunk_id,
                Chunk.material_id,
                Chunk.page_start,
                Chunk.title,
                Chunk.section_title,
                Material.file_name,
                Material.deleted_at,
            )
            .join(Question, Question.id == Attempt.question_id)
            .outerjoin(Chunk, Chunk.id == Question.chunk_id)
            .outerjoin(Material, Material.id == Chunk.material_id)
            .where(Attempt.user_id == user_id, Question.course_id == course_id)
            .ext(distinct_on(Attempt.question_id))
            .order_by(Attempt.question_id, Attempt.created_at.desc())
        )
        if before is not None:
            query = query.where(Attempt.created_at < before)
        rows = await self.session.execute(query)
        return [
            LatestAnswer(
                question_id=qid,
                score=score,
                verdict=verdict,
                answered_at=at,
                question_active=status == "active",
                chunk_id=chunk_id,
                material_id=material_id,
                page=page,
                slide_title=title,
                section_title=section,
                file_name=None if deleted_at else file_name,
            )
            for (
                qid, score, verdict, at, status, chunk_id, material_id, page, title, section,
                file_name, deleted_at,
            ) in rows
        ]  # fmt: skip

    async def active_days(self, user_id: UUID, tz: str, since: datetime) -> list[date]:
        """The student's local dates with at least one answer."""
        day = func.date(func.timezone(tz, Attempt.created_at))
        rows = await self.session.execute(
            select(day).where(Attempt.user_id == user_id, Attempt.created_at >= since).distinct()
        )
        return list(rows.scalars())
