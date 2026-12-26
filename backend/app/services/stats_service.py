"""StatsService (L2, spec §6.14, F16): study time, the streak and the stats page.

The numbers come from what is already saved (answers, finished quizzes and
mock exams, review logs, questions to the tutor) plus the study time the
study pages send in heartbeats. Days are the student's local dates; the
study-day rule itself is in app.domain.streak.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from uuid import UUID

from app.core.clock import Clock
from app.core.errors import ValidationFailed
from app.domain.mastery import course_mastery
from app.domain.streak import (
    DayCounts,
    compute_streak,
    last_week,
    longest_streak,
    study_days,
)
from app.repositories.account_repo import AccountRepository
from app.repositories.attempt_repo import AttemptRepository
from app.repositories.course_repo import CourseRepository
from app.repositories.stats_repo import Span, StatsRepository
from app.repositories.study_session_repo import StudySessionRepository
from app.schemas.progress import DayOut, StreakOut, TodayOut
from app.schemas.stats import (
    ActivityDayOut,
    HeartbeatIn,
    MasteryRowOut,
    StatsOverviewOut,
    TypeAccuracyOut,
    WeakTopicOut,
)
from app.services.access_service import AccessService
from app.services.roadmap_service import RoadmapService

DEFAULT_TZ = "Africa/Cairo"
DEFAULT_DAYS = 30
MAX_DAYS = 400  # what one request can cover
TYPE_ORDER = ("mcq", "true_false", "short", "multi")

# Weak topics (spec §6.14): low mastery on enough answers, or recent mistakes.
WEAK_MASTERY = 0.6
WEAK_MIN_ANSWERED = 3
WEAK_MIN_RECENT_ERRORS = 2
RECENT_DAYS = 14
WEAK_LIMIT = 5


@dataclass(frozen=True)
class _Days:
    """Per-day counts over a span, as the repository returns them."""

    seconds: dict[date, int]
    answers: dict[date, tuple[int, float]]  # count, sum of scores
    quizzes: dict[date, int]
    exams: dict[date, int]
    reviews: dict[date, int]
    tutor: dict[date, int]

    def counts(self) -> dict[date, DayCounts]:
        keys: set[date] = set()
        for part in (
            self.seconds,
            self.answers,
            self.quizzes,
            self.exams,
            self.reviews,
            self.tutor,
        ):
            keys |= part.keys()
        return {
            day: DayCounts(
                seconds=self.seconds.get(day, 0),
                quizzes=self.quizzes.get(day, 0) + self.exams.get(day, 0),
                reviews=self.reviews.get(day, 0),
                answers=self.answers.get(day, (0, 0.0))[0],
                tutor=self.tutor.get(day, 0),
            )
            for day in keys
        }


class StatsService:
    def __init__(
        self,
        stats: StatsRepository,
        attempts: AttemptRepository,
        courses: CourseRepository,
        roadmap: RoadmapService,
        accounts: AccountRepository,
        access: AccessService,
        clock: Clock,
        sessions: StudySessionRepository | None = None,
    ):
        self.sessions = sessions
        self.stats = stats
        self.attempts = attempts
        self.courses = courses
        self.roadmap = roadmap
        self.accounts = accounts
        self.access = access
        self.clock = clock

    async def heartbeat(self, user_id: UUID, req: HeartbeatIn) -> None:
        """Adds active study time. Never more than the time since the last
        heartbeat, so two open tabs don't count the same minute twice."""
        if req.course_id is not None:
            await self.access.get_access(user_id, req.course_id)
        now = self.clock.now()
        seconds = req.active_seconds
        last = await self.stats.last_beat_at(user_id)
        if last is not None:
            seconds = min(seconds, max(0, int((now - last).total_seconds()) + 1))
        if seconds <= 0:
            return
        today = self.clock.today_for(await self._tz(user_id))
        await self.stats.add_seconds(user_id, req.course_id, today, seconds, now)
        if req.study_session_id is not None and self.sessions is not None:
            await self.sessions.add_active_seconds(req.study_session_id, user_id, seconds)

    async def streak(self, user_id: UUID) -> StreakOut:
        tz = await self._tz(user_id)
        today = self.clock.today_for(tz)
        days = (await self._days(user_id, Span(tz, None, today))).counts()
        studied = study_days(days, await self.stats.first_timed_day(user_id))
        info = compute_streak(studied, today)
        now = days.get(today, DayCounts())
        return StreakOut(
            current=info.current,
            longest=longest_streak(studied),
            today_done=info.today_done,
            today=TodayOut(minutes=now.seconds // 60, quizzes=now.quizzes, reviews=now.reviews),
            week=[DayOut(date=d, active=on) for d, on in last_week(studied, today)],
        )

    async def activity(
        self, user_id: UUID, start: date | None, end: date | None, course_id: UUID | None
    ) -> list[ActivityDayOut]:
        """Every day of the range, oldest first. Counts are for the course
        when one is given; a study day is always about the whole day."""
        if course_id is not None:
            await self.access.get_access(user_id, course_id)
        tz = await self._tz(user_id)
        start, end = self._range(start, end, self.clock.today_for(tz))
        whole = await self._days(user_id, Span(tz, start, end))
        picked = whole
        if course_id is not None:
            picked = await self._days(user_id, Span(tz, start, end, course_id))
        timed_from = await self.stats.first_timed_day(user_id)
        studied = study_days(whole.counts(), timed_from)

        out = []
        for offset in range((end - start).days + 1):
            day = start + timedelta(days=offset)
            answered, score = picked.answers.get(day, (0, 0.0))
            timed = timed_from is not None and day >= timed_from
            out.append(
                ActivityDayOut(
                    date=day,
                    minutes=picked.seconds.get(day, 0) // 60 if timed else None,
                    questions=answered,
                    accuracy=score / answered if answered else None,
                    quizzes=picked.quizzes.get(day, 0) + picked.exams.get(day, 0),
                    reviews=picked.reviews.get(day, 0),
                    qualifying=day in studied,
                )
            )
        return out

    async def overview(
        self, user_id: UUID, course_id: UUID | None, start: date | None, end: date | None
    ) -> StatsOverviewOut:
        if course_id is not None:
            await self.access.get_access(user_id, course_id)
        tz = await self._tz(user_id)
        start, end = self._range(start, end, self.clock.today_for(tz))
        span = Span(tz, start, end, course_id)
        days = await self._days(user_id, span)
        questions = sum(n for n, _ in days.answers.values())
        score = sum(total for _, total in days.answers.values())
        by_type = await self.stats.answers_by_type(user_id, span)
        return StatsOverviewOut(
            course_id=course_id,
            start=start,
            end=end,
            timed_from=await self.stats.first_timed_day(user_id),
            minutes=sum(days.seconds.values()) // 60,
            questions=questions,
            accuracy=score / questions if questions else None,
            quizzes=sum(days.quizzes.values()),
            exams=sum(days.exams.values()),
            reviews=sum(days.reviews.values()),
            by_type=[
                TypeAccuracyOut(
                    type=kind,
                    answered=by_type[kind][0],
                    accuracy=by_type[kind][1] / by_type[kind][0],
                )
                for kind in TYPE_ORDER
                if kind in by_type
            ],
            mastery=await self._mastery(user_id, course_id),
        )

    async def weak_topics(
        self, user_id: UUID, course_id: UUID | None, limit: int = WEAK_LIMIT
    ) -> list[WeakTopicOut]:
        """Topics to practise: mastery under 60% on 3 or more answered
        questions, or 2 or more mistakes in the last 14 days. Weakest first."""
        if course_id is not None:
            await self.access.get_access(user_id, course_id)
            course_ids = [course_id]
        else:
            course_ids = await self.access.course_ids_for(user_id)
        since = self.clock.now() - timedelta(days=RECENT_DAYS)
        weak = []
        for cid in course_ids:
            course = await self.courses.get(cid)
            roadmap = await self.roadmap.get_roadmap(user_id, cid)
            misses = await self.stats.misses_since(user_id, cid, since)
            for topic in roadmap.topics:
                errors = sum(
                    1
                    for material_id, page in misses
                    if material_id == topic.material_id
                    and page is not None
                    and topic.page_from <= page <= topic.page_to
                )
                mastery, answered = topic.my.mastery, topic.my.answered
                low = mastery is not None and mastery < WEAK_MASTERY
                if (low and answered >= WEAK_MIN_ANSWERED) or errors >= WEAK_MIN_RECENT_ERRORS:
                    weak.append(
                        WeakTopicOut(
                            topic_id=topic.id,
                            course_id=cid,
                            course_name=course.name if course else "",
                            name=topic.name,
                            mastery=mastery,
                            answered=answered,
                            recent_errors=errors,
                            material_id=topic.material_id,
                            page_from=topic.page_from,
                            page_to=topic.page_to,
                        )
                    )
        weak.sort(key=lambda t: (t.mastery if t.mastery is not None else 1.0, -t.recent_errors))
        return weak[:limit]

    # ---- helpers ----

    async def _days(self, user_id: UUID, span: Span) -> _Days:
        return _Days(
            seconds=await self.stats.seconds_by_day(user_id, span),
            answers=await self.stats.answers_by_day(user_id, span),
            quizzes=await self.stats.quizzes_by_day(user_id, span),
            exams=await self.stats.exams_by_day(user_id, span),
            reviews=await self.stats.reviews_by_day(user_id, span),
            tutor=await self.stats.tutor_by_day(user_id, span) if span.course_id is None else {},
        )

    async def _mastery(self, user_id: UUID, course_id: UUID | None) -> list[MasteryRowOut]:
        """Each topic of the course, in roadmap order; or, for all courses,
        each course with the same mastery its course card shows."""
        if course_id is not None:
            roadmap = await self.roadmap.get_roadmap(user_id, course_id)
            return [
                MasteryRowOut(
                    course_id=course_id,
                    topic_id=t.id,
                    name=t.name,
                    mastery=t.my.mastery,
                    answered=t.my.answered,
                )
                for t in roadmap.topics
            ]
        rows = []
        for course, _role in await self.courses.list_for_user(user_id):
            latest = await self.attempts.latest_per_question(user_id, course.id)
            rows.append(
                MasteryRowOut(
                    course_id=course.id,
                    topic_id=None,
                    name=course.name,
                    mastery=course_mastery([a.score for a in latest]),
                    answered=len(latest),
                )
            )
        return rows

    @staticmethod
    def _range(start: date | None, end: date | None, today: date) -> tuple[date, date]:
        """The asked days, ending today at the latest; the last 30 by default."""
        end = min(end or today, today)
        start = start or end - timedelta(days=DEFAULT_DAYS - 1)
        if start > end:
            raise ValidationFailed("Pick a first day on or before the last day.")
        if (end - start).days + 1 > MAX_DAYS:
            raise ValidationFailed(f"Pick at most {MAX_DAYS} days.")
        return start, end

    async def _tz(self, user_id: UUID) -> str:
        profile = await self.accounts.get_profile(user_id)
        return profile.timezone if profile and profile.timezone else DEFAULT_TZ
