"""The shared question bank."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import case, func, literal, select

from app.core.types import QuestionDraft
from app.db.models import Attempt, Question, Quiz, QuizItem
from app.repositories.base import BaseRepository


class QuestionRepository(BaseRepository):
    async def get(self, question_id: UUID) -> Question | None:
        return await self._one_or_none(select(Question).where(Question.id == question_id))

    async def insert_many(self, course_id: UUID, drafts: Sequence[QuestionDraft]) -> list[Question]:
        rows = [
            Question(
                course_id=course_id,
                chunk_id=d.chunk_id,
                type=d.type,
                difficulty=d.difficulty,
                question=d.question,
                options=d.options,
                correct_index=d.correct_index,
                correct_indexes=d.correct_indexes,
                reference_answer=d.reference_answer,
                key_points=d.key_points,
                explanation=d.explanation,
                model=d.model,
                prompt_version=d.prompt_version,
                past_paper_id=d.past_paper_id,
                paper_slot=d.paper_slot,
            )
            for d in drafts
        ]
        self.session.add_all(rows)
        await self.session.flush()
        return rows

    async def candidates_for_chunks(
        self,
        chunk_ids: Sequence[UUID],
        user_id: UUID,
        types: Sequence[str],
        limit: int,
        *,
        unseen_first: bool = False,
        prefer_difficulty: str | None = None,
    ) -> list[Question]:
        """Active questions for these slides, ranked for this student:
        last answered wrong or partly first, then never seen, then the rest.
        unseen_first (mock exams) puts the never-seen ones first instead.
        Questions written for a past paper are left out: they are one
        student's, for exams like that paper.
        Within each of those, spread over the slides: every slide's first
        question, then every slide's second..., so a quiz or exam doesn't ask
        about one slide twice while other slides have questions.
        With prefer_difficulty, a slide's question of that difficulty comes
        first (a study session's quiz, by the student's mastery).
        (Joins the student's own attempts, hence user_id.)"""
        last_verdict = (
            select(Attempt.verdict)
            .where(Attempt.question_id == Question.id, Attempt.user_id == user_id)
            .order_by(Attempt.created_at.desc())
            .limit(1)
            .scalar_subquery()
        )
        missed, unseen = last_verdict.in_(("wrong", "partially_correct")), last_verdict.is_(None)
        first, second = (unseen, missed) if unseen_first else (missed, unseen)
        priority = case((first, 0), (second, 1), else_=2)
        fit = (
            case((Question.difficulty == prefer_difficulty, 0), else_=1)
            if prefer_difficulty
            else literal(0)
        )
        ranked = (
            select(
                Question.id,
                Question.chunk_id,
                Question.created_at,
                priority.label("priority"),
                fit.label("fit"),
            )
            .where(
                Question.chunk_id.in_(chunk_ids),
                Question.status == "active",
                Question.type.in_(types),
                Question.past_paper_id.is_(None),
            )
            .subquery()
        )
        turn = func.row_number().over(
            partition_by=(ranked.c.priority, ranked.c.chunk_id),
            order_by=(ranked.c.fit, ranked.c.created_at, ranked.c.id),
        )
        spread = select(
            ranked.c.id, ranked.c.priority, ranked.c.created_at, turn.label("turn")
        ).subquery()
        rows = await self.session.execute(
            select(Question)
            .join(spread, spread.c.id == Question.id)
            .order_by(spread.c.priority, spread.c.turn, spread.c.created_at, Question.id)
            .limit(limit)
        )
        return list(rows.scalars())

    async def count_by_type(
        self, chunk_ids: Sequence[UUID], user_id: UUID | None = None
    ) -> dict[str, int]:
        """Active questions on these slides, per type; with user_id, only the
        ones this student has not been given yet (in a quiz, or answered)."""
        query = select(Question.type, func.count()).where(
            Question.chunk_id.in_(chunk_ids),
            Question.status == "active",
            Question.past_paper_id.is_(None),
        )
        if user_id is not None:
            answered = select(Attempt.id).where(
                Attempt.question_id == Question.id, Attempt.user_id == user_id
            )
            served = (
                select(QuizItem.id)
                .join(Quiz, Quiz.id == QuizItem.quiz_id)
                .where(QuizItem.question_id == Question.id, Quiz.user_id == user_id)
            )
            query = query.where(~answered.exists(), ~served.exists())
        rows = await self.session.execute(query.group_by(Question.type))
        return {kind: n for kind, n in rows.all()}

    async def existing_texts(self, chunk_ids: Sequence[UUID]) -> list[str]:
        """Passed to the generator so it does not write duplicates."""
        rows = await self.session.execute(
            select(Question.question).where(Question.chunk_id.in_(chunk_ids))
        )
        return list(rows.scalars())
