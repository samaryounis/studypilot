"""AccessService: the single owner of "who may do what" (L1)."""

from datetime import timedelta
from uuid import UUID

from app.core.clock import Clock
from app.core.errors import ExamRunning, Forbidden, NotFound
from app.core.types import CourseAccess
from app.db.models import Exam
from app.domain.exam_builder import GRACE_SEC
from app.repositories.account_repo import AccountRepository
from app.repositories.course_repo import CourseRepository
from app.repositories.exam_repo import ExamRepository

IN_EXAM = (
    "You're taking a mock exam in this course. The tutor and quizzes come back "
    "once you submit it or the time is up."
)


class AccessService:
    def __init__(
        self,
        courses: CourseRepository,
        accounts: AccountRepository,
        exams: ExamRepository | None = None,
        clock: Clock | None = None,
    ):
        self.courses = courses
        self.accounts = accounts
        self.exams = exams
        self.clock = clock or Clock()

    async def get_access(self, user_id: UUID, course_id: UUID) -> CourseAccess:
        """Membership or NotFound. Never Forbidden: a non-member must not even
        learn that the course exists."""
        member = await self.courses.get_membership(course_id, user_id)
        if member is None:
            raise NotFound("Course not found")
        return CourseAccess(course_id=course_id, user_id=user_id, role=member.role)

    async def require_admin(self, user_id: UUID, course_id: UUID) -> CourseAccess:
        access = await self.get_access(user_id, course_id)
        if not access.is_admin:
            raise Forbidden("Only the class admin can do this")
        return access

    async def running_exam(self, user_id: UUID, course_id: UUID) -> Exam | None:
        """The student's mock exam on this course that still takes answers."""
        if self.exams is None:
            return None
        since = self.clock.now() - timedelta(seconds=GRACE_SEC)
        return await self.exams.running(user_id, course_id, since)

    async def in_exam(self, user_id: UUID, course_id: UUID) -> bool:
        return await self.running_exam(user_id, course_id) is not None

    async def ensure_not_in_exam(self, user_id: UUID, course_id: UUID) -> None:
        """The exam lock (spec §5.3.3 rule 5): no tutor answers, searches or
        quizzes on a course while its mock exam runs, so the exam stays an
        honest practice. Planner replies (what's due, add a task) still work."""
        exam = await self.running_exam(user_id, course_id)
        if exam is not None:
            raise ExamRunning(IN_EXAM, {"exam_id": str(exam.id)})

    async def course_ids_for(self, user_id: UUID) -> list[UUID]:
        return await self.courses.course_ids_for(user_id)

    async def ensure_can_create_course(self, user_id: UUID) -> None:
        profile = await self.accounts.get_profile(user_id)
        if profile is None or not profile.can_create_course:
            raise Forbidden("You are not allowed to create courses")
