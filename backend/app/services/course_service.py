"""CourseService: the course lifecycle (L3). MVP: create, list, detail, rename, delete.
Joining by invite code and member management come with multi-user."""

from uuid import UUID

from app.repositories.course_repo import CourseRepository
from app.repositories.material_repo import MaterialRepository
from app.schemas.courses import (
    CourseCreate,
    CourseCreatedOut,
    CourseDetailOut,
    CourseOut,
    CourseUpdate,
)
from app.services.access_service import AccessService


class CourseService:
    def __init__(
        self, courses: CourseRepository, materials: MaterialRepository, access: AccessService
    ):
        self.courses = courses
        self.materials = materials
        self.access = access

    async def create(self, user_id: UUID, data: CourseCreate) -> CourseCreatedOut:
        await self.access.ensure_can_create_course(user_id)
        course = await self.courses.create(created_by=user_id, **data.model_dump())
        await self.courses.add_member(course.id, user_id, role="admin")
        return CourseCreatedOut(
            **_course_fields(course), role="admin", invite_code=course.invite_code
        )

    async def list_my_courses(self, user_id: UUID) -> list[CourseOut]:
        return [
            CourseOut(**_course_fields(course), role=role)
            for course, role in await self.courses.list_for_user(user_id)
        ]

    async def get_detail(self, user_id: UUID, course_id: UUID) -> CourseDetailOut:
        access = await self.access.get_access(user_id, course_id)
        course = await self.courses.get(course_id)
        materials = await self.materials.list_for_course(course_id)
        return CourseDetailOut(
            **_course_fields(course), role=access.role, material_count=len(materials)
        )

    async def rename(self, user_id: UUID, course_id: UUID, data: CourseUpdate) -> CourseOut:
        access = await self.access.require_admin(user_id, course_id)
        course = await self.courses.rename(course_id, data.name.strip())
        return CourseOut(**_course_fields(course), role=access.role)

    async def delete(self, user_id: UUID, course_id: UUID) -> None:
        """Hide the course from everyone. Its files, chats and quiz results stay
        in the database, so a course deleted by mistake can be brought back."""
        await self.access.require_admin(user_id, course_id)
        await self.courses.archive(course_id)


def _course_fields(course) -> dict:
    return {
        "id": course.id,
        "name": course.name,
        "code": course.code,
        "term": course.term,
        "color": course.color,
        "created_at": course.created_at,
    }
