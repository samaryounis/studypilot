"""UsageService (L1): the daily limits, so one person can't use up the AI
allowance everyone shares. Counted from what was saved today (the student's
local day): questions to the tutor and quizzes started. A reply that failed
was not saved, so it doesn't count. Site admins have no limit."""

from datetime import datetime, time
from zoneinfo import ZoneInfo

from app.core.clock import Clock
from app.core.errors import QuotaExceeded
from app.core.types import CurrentUser
from app.repositories.account_repo import AccountRepository
from app.repositories.chat_repo import ChatRepository
from app.repositories.exam_repo import ExamRepository
from app.repositories.quiz_repo import QuizRepository
from app.schemas.access import UsageOut

DEFAULT_TZ = "Africa/Cairo"


class UsageService:
    def __init__(
        self,
        chats: ChatRepository,
        quizzes: QuizRepository,
        accounts: AccountRepository,
        clock: Clock,
        *,
        question_limit: int,
        quiz_limit: int,
        exams: ExamRepository | None = None,
    ):
        self.exams = exams
        self.chats = chats
        self.quizzes = quizzes
        self.accounts = accounts
        self.clock = clock
        self.question_limit = question_limit
        self.quiz_limit = quiz_limit

    async def today(self, user: CurrentUser) -> UsageOut:
        since = await self._day_start(user)
        return UsageOut(
            questions_used=await self.chats.questions_since(user.id, since),
            questions_limit=None if user.is_admin else self.question_limit,
            quizzes_used=await self._started(user, since),
            quizzes_limit=None if user.is_admin else self.quiz_limit,
        )

    async def ensure_can_ask(self, user: CurrentUser) -> None:
        if user.is_admin:
            return
        used = await self.chats.questions_since(user.id, await self._day_start(user))
        if used >= self.question_limit:
            raise QuotaExceeded(
                f"You've asked {self.question_limit} questions today, the daily limit. "
                "You can ask more after midnight."
            )

    async def ensure_can_quiz(self, user: CurrentUser) -> None:
        if user.is_admin:
            return
        used = await self._started(user, await self._day_start(user))
        if used >= self.quiz_limit:
            raise QuotaExceeded(
                f"You've started {self.quiz_limit} quizzes and exams today, the daily limit. "
                "You can start more after midnight."
            )

    async def _started(self, user: CurrentUser, since: datetime) -> int:
        """Quizzes and mock exams started since a moment: both write questions."""
        exams = await self.exams.started_since(user.id, since) if self.exams else 0
        return await self.quizzes.started_since(user.id, since) + exams

    async def _day_start(self, user: CurrentUser) -> datetime:
        profile = await self.accounts.get_profile(user.id)
        tz = ZoneInfo(profile.timezone if profile else DEFAULT_TZ)
        return datetime.combine(self.clock.now().astimezone(tz).date(), time(), tzinfo=tz)
