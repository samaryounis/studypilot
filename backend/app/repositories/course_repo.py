"""Courses and membership: the data every permission check depends on."""

import secrets
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert

from app.db.models import Course, CourseMember
from app.repositories.base import BaseRepository

_INVITE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O or 1/I mix-ups


def _new_invite_code() -> str:
    return "".join(secrets.choice(_INVITE_ALPHABET) for _ in range(8))


class CourseRepository(BaseRepository):
    async def create(
        self,
        name: str,
        created_by: UUID,
        code: str | None = None,
        term: str | None = None,
        color: str | None = None,
    ) -> Course:
        course = Course(
            name=name,
            code=code,
            term=term,
            color=color,
            created_by=created_by,
            invite_code=_new_invite_code(),
        )
        self.session.add(course)
        await self.session.flush()
        await self.session.refresh(course)
        return course

    async def get(self, course_id: UUID) -> Course | None:
        return await self._one_or_none(select(Course).where(Course.id == course_id))

    async def list_for_user(self, user_id: UUID) -> list[tuple[Course, str]]:
        rows = await self.session.execute(
            select(Course, CourseMember.role)
            .join(CourseMember, CourseMember.course_id == Course.id)
            .where(CourseMember.user_id == user_id, Course.archived_at.is_(None))
            .order_by(Course.created_at)
        )
        return [(course, role) for course, role in rows.all()]

    async def add_member(self, course_id: UUID, user_id: UUID, role: str) -> None:
        # Idempotent: joining twice does nothing.
        await self.session.execute(
            insert(CourseMember)
            .values(course_id=course_id, user_id=user_id, role=role)
            .on_conflict_do_nothing()
        )

    async def get_membership(self, course_id: UUID, user_id: UUID) -> CourseMember | None:
        """A deleted (archived) course has no members as far as the app goes."""
        return await self._one_or_none(
            select(CourseMember)
            .join(Course, Course.id == CourseMember.course_id)
            .where(
                CourseMember.course_id == course_id,
                CourseMember.user_id == user_id,
                Course.archived_at.is_(None),
            )
        )

    async def rename(self, course_id: UUID, name: str) -> Course:
        course = await self.get(course_id)
        course.name = name
        await self.session.flush()
        return course

    async def archive(self, course_id: UUID) -> None:
        await self.session.execute(
            update(Course).where(Course.id == course_id).values(archived_at=func.now())
        )

    async def course_ids_for(self, user_id: UUID) -> list[UUID]:
        rows = await self.session.execute(
            select(CourseMember.course_id)
            .join(Course, Course.id == CourseMember.course_id)
            .where(CourseMember.user_id == user_id, Course.archived_at.is_(None))
        )
        return list(rows.scalars())
