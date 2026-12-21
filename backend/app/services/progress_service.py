"""ProgressService (L2): what the student's answers say about them.

Mastery, its change over the week, and the slides to review, per course; and
the study streak. The rules live in app.domain; this class fetches and shapes.
"""

from datetime import timedelta
from uuid import UUID

from app.core.clock import Clock
from app.domain.mastery import (
    MissedQuestion,
    course_mastery,
    is_missed,
    mastery_change,
    rank_weak,
    slide_place,
    weak_spot_label,
)
from app.domain.streak import compute_streak, last_week
from app.repositories.account_repo import AccountRepository
from app.repositories.attempt_repo import AttemptRepository, LatestAnswer
from app.repositories.chat_repo import ChatRepository
from app.schemas.progress import CourseProgressOut, DayOut, StreakOut, WeakSpotOut
from app.services.access_service import AccessService

WEAK_SPOTS = 3  # shown under "Review next"
STREAK_LOOKBACK_DAYS = 400
DEFAULT_TZ = "Africa/Cairo"


class ProgressService:
    def __init__(
        self,
        attempts: AttemptRepository,
        chats: ChatRepository,
        accounts: AccountRepository,
        access: AccessService,
        clock: Clock,
    ):
        self.attempts = attempts
        self.chats = chats
        self.accounts = accounts
        self.access = access
        self.clock = clock

    async def course_progress(self, user_id: UUID, course_id: UUID) -> CourseProgressOut:
        await self.access.get_access(user_id, course_id)
        latest = await self.attempts.latest_per_question(user_id, course_id)
        week_ago = self.clock.now() - timedelta(days=7)
        before = await self.attempts.latest_per_question(user_id, course_id, before=week_ago)

        now = course_mastery([a.score for a in latest])
        then = course_mastery([a.score for a in before])
        missed = [a for a in latest if is_missed(a.verdict)]
        return CourseProgressOut(
            course_id=course_id,
            mastery=now,
            week_change=mastery_change(now, then),
            answered=len(latest),
            weak_spots=self._weak_spots(missed),
            to_review=len(missed),
        )

    @staticmethod
    def _weak_spots(missed: list[LatestAnswer]) -> list[WeakSpotOut]:
        """Grouped by slide title within a file, so a topic spread over a few
        slides shows once. Only slides that can still be opened count."""

        def label(a: LatestAnswer) -> str:
            return weak_spot_label(a.slide_title, a.section_title, a.file_name, a.page)

        openable = [a for a in missed if a.chunk_id and a.file_name]
        first: dict[tuple, LatestAnswer] = {}  # the slide a group opens on
        for a in sorted(openable, key=lambda a: a.answered_at, reverse=True):
            first.setdefault((a.material_id, label(a)), a)
        ranked = rank_weak(
            (
                MissedQuestion(group=(a.material_id, label(a)), recency=a.answered_at.timestamp())
                for a in openable
            ),
            WEAK_SPOTS,
        )
        return [
            WeakSpotOut(
                label=group[1],
                where=slide_place(first[group].file_name, first[group].page),
                wrong=wrong,
                material_id=first[group].material_id,
                file_name=first[group].file_name,
                page=first[group].page,
            )
            for group, wrong in ranked
        ]

    async def streak(self, user_id: UUID) -> StreakOut:
        profile = await self.accounts.get_profile(user_id)
        tz = profile.timezone if profile else DEFAULT_TZ
        since = self.clock.now() - timedelta(days=STREAK_LOOKBACK_DAYS)
        days = set(await self.attempts.active_days(user_id, tz, since))
        days |= set(await self.chats.active_days(user_id, tz, since))
        today = self.clock.today_for(tz)
        info = compute_streak(days, today)
        return StreakOut(
            current=info.current,
            today_done=info.today_done,
            week=[DayOut(date=d, active=on) for d, on in last_week(days, today)],
        )
