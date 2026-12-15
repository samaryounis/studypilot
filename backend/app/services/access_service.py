"""AccessService: the single owner of "who may do what" (L1)."""

from uuid import UUID

from app.core.errors import Forbidden, NotFound
from app.core.types import CourseAccess
from app.repositories.account_repo import AccountRepository
from app.repositories.course_repo import CourseRepository


class AccessService:
    def __init__(self, courses: CourseRepository, accounts: AccountRepository):
        self.courses = courses
        self.accounts = accounts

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

    async def course_ids_for(self, user_id: UUID) -> list[UUID]:
        return await self.courses.course_ids_for(user_id)

    async def ensure_can_create_course(self, user_id: UUID) -> None:
        profile = await self.accounts.get_profile(user_id)
        if profile is None or not profile.can_create_course:
            raise Forbidden("You are not allowed to create courses")
