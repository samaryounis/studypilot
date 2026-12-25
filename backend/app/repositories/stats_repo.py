"""Study time, and the counts behind the stats page (spec §7.18, StatsRepository).

Every count is read from the table that already records it: answers
(attempts), finished quizzes, graded mock exams, review logs and questions to
the tutor. Days are the student's local dates: each timestamp is turned into
one with the student's timezone inside the query.
"""

from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import Select, func, select
from sqlalchemy.dialects.postgresql import insert

from app.db.models import (
    Attempt,
    ChatMessage,
    ChatThread,
    Chunk,
    Exam,
    Question,
    Quiz,
    ReviewItem,
    ReviewLog,
    StudyTime,
)
from app.db.models.progress import DAY_SECONDS
from app.repositories.base import BaseRepository


@dataclass(frozen=True)
class Span:
    """Local days from `start` to `end`, both included, in one course or all."""

    tz: str
    start: date | None  # None: from the very first day
    end: date
    course_id: UUID | None = None  # None: every course


def _local_day(tz: str, column):
    return func.date(func.timezone(tz, column))


def _within(query: Select, day, span: Span) -> Select:
    query = query.where(day <= span.end)
    return query.where(day >= span.start) if span.start else query


class StatsRepository(BaseRepository):
    # ---- study time ----

    async def add_seconds(
        self, user_id: UUID, course_id: UUID | None, day: date, seconds: int, now: datetime
    ) -> None:
        """Adds to the day's row for the course (made on the first heartbeat)."""
        stmt = insert(StudyTime).values(
            user_id=user_id,
            course_id=course_id,
            local_date=day,
            seconds=min(seconds, DAY_SECONDS),
            last_beat_at=now,
        )
        keys = [StudyTime.user_id, StudyTime.local_date]
        if course_id is None:
            where = StudyTime.course_id.is_(None)
        else:
            keys.insert(1, StudyTime.course_id)
            where = StudyTime.course_id.is_not(None)
        await self.session.execute(
            stmt.on_conflict_do_update(
                index_elements=keys,
                index_where=where,
                set_={
                    "seconds": func.least(StudyTime.seconds + stmt.excluded.seconds, DAY_SECONDS),
                    "last_beat_at": stmt.excluded.last_beat_at,
                },
            )
        )

    async def last_beat_at(self, user_id: UUID) -> datetime | None:
        return await self._one_or_none(
            select(func.max(StudyTime.last_beat_at)).where(StudyTime.user_id == user_id)
        )

    async def first_timed_day(self, user_id: UUID) -> date | None:
        """The first day the student's study time was timed."""
        return await self._one_or_none(
            select(func.min(StudyTime.local_date)).where(StudyTime.user_id == user_id)
        )

    async def seconds_by_day(self, user_id: UUID, span: Span) -> dict[date, int]:
        day = StudyTime.local_date
        query = _within(
            select(day, func.sum(StudyTime.seconds)).where(StudyTime.user_id == user_id), day, span
        )
        if span.course_id:
            query = query.where(StudyTime.course_id == span.course_id)
        rows = await self.session.execute(query.group_by(day))
        return {d: int(s) for d, s in rows.all()}

    # ---- what the student did ----

    async def answers_by_day(self, user_id: UUID, span: Span) -> dict[date, tuple[int, float]]:
        """Questions answered and the sum of their scores, per day."""
        day = _local_day(span.tz, Attempt.created_at)
        query = _within(
            select(day, func.count(), func.sum(Attempt.score)).where(Attempt.user_id == user_id),
            day,
            span,
        )
        if span.course_id:
            query = query.join(Question, Question.id == Attempt.question_id).where(
                Question.course_id == span.course_id
            )
        rows = await self.session.execute(query.group_by(day))
        return {d: (int(n), float(total)) for d, n, total in rows.all()}

    async def quizzes_by_day(self, user_id: UUID, span: Span) -> dict[date, int]:
        day = _local_day(span.tz, Quiz.finished_at)
        query = _within(
            select(day, func.count()).where(
                Quiz.user_id == user_id, Quiz.status == "finished", Quiz.finished_at.is_not(None)
            ),
            day,
            span,
        )
        if span.course_id:
            query = query.where(Quiz.course_id == span.course_id)
        return await self._counts(query.group_by(day))

    async def exams_by_day(self, user_id: UUID, span: Span) -> dict[date, int]:
        """Mock exams handed in (or ended by the time), per day."""
        day = _local_day(span.tz, Exam.submitted_at)
        query = _within(
            select(day, func.count()).where(
                Exam.user_id == user_id, Exam.status == "graded", Exam.submitted_at.is_not(None)
            ),
            day,
            span,
        )
        if span.course_id:
            query = query.where(Exam.course_id == span.course_id)
        return await self._counts(query.group_by(day))

    async def reviews_by_day(self, user_id: UUID, span: Span) -> dict[date, int]:
        """Review cards answered, per day."""
        day = _local_day(span.tz, ReviewLog.reviewed_at)
        query = _within(select(day, func.count()).where(ReviewLog.user_id == user_id), day, span)
        if span.course_id:
            query = query.join(ReviewItem, ReviewItem.id == ReviewLog.review_item_id).where(
                ReviewItem.course_id == span.course_id
            )
        return await self._counts(query.group_by(day))

    async def tutor_by_day(self, user_id: UUID, span: Span) -> dict[date, int]:
        """Questions asked to the tutor, per day."""
        day = _local_day(span.tz, ChatMessage.created_at)
        query = _within(
            select(day, func.count())
            .join(ChatThread, ChatThread.id == ChatMessage.thread_id)
            .where(ChatThread.user_id == user_id, ChatMessage.role == "user"),
            day,
            span,
        )
        if span.course_id:
            query = query.where(ChatThread.course_id == span.course_id)
        return await self._counts(query.group_by(day))

    async def answers_by_type(self, user_id: UUID, span: Span) -> dict[str, tuple[int, float]]:
        """Answers and the sum of their scores, per question type."""
        day = _local_day(span.tz, Attempt.created_at)
        query = _within(
            select(Question.type, func.count(), func.sum(Attempt.score))
            .join(Question, Question.id == Attempt.question_id)
            .where(Attempt.user_id == user_id),
            day,
            span,
        )
        if span.course_id:
            query = query.where(Question.course_id == span.course_id)
        rows = await self.session.execute(query.group_by(Question.type))
        return {kind: (int(n), float(total)) for kind, n, total in rows.all()}

    async def misses_since(
        self, user_id: UUID, course_id: UUID, since: datetime
    ) -> list[tuple[UUID, int]]:
        """(file, slide) of each wrong or half-right answer in the course since
        a moment: every answer, not only the latest per question."""
        rows = await self.session.execute(
            select(Chunk.material_id, Chunk.page_start)
            .select_from(Attempt)
            .join(Question, Question.id == Attempt.question_id)
            .join(Chunk, Chunk.id == Question.chunk_id)
            .where(
                Attempt.user_id == user_id,
                Question.course_id == course_id,
                Attempt.created_at >= since,
                Attempt.verdict != "correct",
            )
        )
        return [(material_id, page) for material_id, page in rows.all()]

    async def _counts(self, query: Select) -> dict[date, int]:
        rows = await self.session.execute(query)
        return {d: int(n) for d, n in rows.all()}
