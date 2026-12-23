"""Past papers, and the questions written like them. A paper is personal:
every read is scoped to its student, except the background jobs' (by id)."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, func, select, update

from app.db.models import Exam, ExamItem, PastPaper, Question
from app.repositories.base import BaseRepository


class PastPaperRepository(BaseRepository):
    async def create(self, paper: PastPaper) -> PastPaper:
        self.session.add(paper)
        await self.session.flush()
        return paper

    async def get(
        self, paper_id: UUID, *, user_id: UUID | None = None, lock: bool = False
    ) -> PastPaper | None:
        """user_id: the student's own only (every request passes it).
        lock: hold the row, and read it again (a job may have changed it)."""
        query = select(PastPaper).where(PastPaper.id == paper_id)
        if user_id is not None:
            query = query.where(PastPaper.user_id == user_id)
        if lock:
            query = query.with_for_update().execution_options(populate_existing=True)
        return await self._one_or_none(query)

    async def list_for_user(self, user_id: UUID, course_id: UUID) -> list[PastPaper]:
        """The newest first."""
        rows = await self.session.execute(
            select(PastPaper)
            .where(PastPaper.user_id == user_id, PastPaper.course_id == course_id)
            .order_by(PastPaper.created_at.desc(), PastPaper.id)
        )
        return list(rows.scalars())

    async def created_since(self, user_id: UUID, since: datetime) -> int:
        return await self.session.scalar(
            select(func.count())
            .select_from(PastPaper)
            .where(PastPaper.user_id == user_id, PastPaper.created_at >= since)
        )

    async def unfinished_ids(self) -> list[UUID]:
        """Papers a restart interrupted while the AI read them or wrote their
        first questions."""
        rows = await self.session.execute(
            select(PastPaper.id).where(PastPaper.status.in_(("reading", "writing")))
        )
        return list(rows.scalars())

    async def delete(self, paper: PastPaper) -> None:
        """Its questions are retired, not deleted: the student's answers to
        them stay in their history (mastery, review)."""
        await self.session.execute(
            update(Question).where(Question.past_paper_id == paper.id).values(status="retired")
        )
        await self.session.execute(delete(PastPaper).where(PastPaper.id == paper.id))

    async def flush(self) -> None:
        await self.session.flush()

    # ---- the questions written like a paper ------------------------------

    @staticmethod
    def _served(user_id: UUID):
        """How often the student was given each question in an exam, and
        when last (no row: never)."""
        return (
            select(
                ExamItem.question_id.label("question_id"),
                func.count().label("times"),
                func.max(Exam.started_at).label("last"),
            )
            .join(Exam, Exam.id == ExamItem.exam_id)
            .where(Exam.user_id == user_id, ExamItem.question_id.is_not(None))
            .group_by(ExamItem.question_id)
            .subquery()
        )

    async def slot_stats(self, paper_ids: Sequence[UUID], user_id: UUID) -> dict[UUID, dict]:
        """Per paper, per slot: (active questions, ones the student hasn't
        been given yet)."""
        if not paper_ids:
            return {}
        given = self._served(user_id)
        rows = await self.session.execute(
            select(
                Question.past_paper_id,
                Question.paper_slot,
                func.count(),
                func.count().filter(given.c.question_id.is_(None)),
            )
            .outerjoin(given, given.c.question_id == Question.id)
            .where(Question.past_paper_id.in_(paper_ids), Question.status == "active")
            .group_by(Question.past_paper_id, Question.paper_slot)
        )
        out: dict[UUID, dict] = {}
        for paper_id, slot, total, unseen in rows.all():
            out.setdefault(paper_id, {})[slot] = (total, unseen)
        return out

    async def slot_texts(self, paper_id: UUID) -> dict[int, list[str]]:
        """Every question written for each slot, the oldest first, so the AI
        doesn't write the same one again."""
        rows = await self.session.execute(
            select(Question.paper_slot, Question.question)
            .where(Question.past_paper_id == paper_id)
            .order_by(Question.created_at, Question.id)
        )
        out: dict[int, list[str]] = {}
        for slot, text in rows.all():
            out.setdefault(slot, []).append(text)
        return out

    async def pick(self, paper_id: UUID, user_id: UUID) -> dict[int, Question]:
        """One question per slot for a new exam: one the student hasn't been
        given yet if there is one, else the one given least often and
        longest ago."""
        given = self._served(user_id)
        times = func.coalesce(given.c.times, 0)
        ranked = (
            select(
                Question.id,
                func.row_number()
                .over(
                    partition_by=Question.paper_slot,
                    order_by=(
                        times,
                        given.c.last.asc().nulls_first(),
                        Question.created_at,
                        Question.id,
                    ),
                )
                .label("turn"),
            )
            .outerjoin(given, given.c.question_id == Question.id)
            .where(Question.past_paper_id == paper_id, Question.status == "active")
            .subquery()
        )
        rows = await self.session.execute(
            select(Question).join(ranked, ranked.c.id == Question.id).where(ranked.c.turn == 1)
        )
        return {q.paper_slot: q for q in rows.scalars()}

    async def exams_taken(self, paper_ids: Sequence[UUID], user_id: UUID) -> dict[UUID, int]:
        if not paper_ids:
            return {}
        rows = await self.session.execute(
            select(Exam.past_paper_id, func.count())
            .where(Exam.user_id == user_id, Exam.past_paper_id.in_(paper_ids))
            .group_by(Exam.past_paper_id)
        )
        return {paper_id: n for paper_id, n in rows.all()}
