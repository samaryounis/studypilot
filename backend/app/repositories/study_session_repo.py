"""Study sessions and their sections (spec §7.10, StudySessionRepository).
Every read is scoped to the student; sections are read through their session."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select, update

from app.db.models import Course, StudySession, StudySessionSection
from app.db.models.progress import OPEN_STATES
from app.repositories.base import BaseRepository

MAX_SECONDS = 24 * 60 * 60  # what one session can add up to (a guard, not a rule)


class StudySessionRepository(BaseRepository):
    async def create(
        self, session_row: StudySession, section_rows: Sequence[StudySessionSection]
    ) -> StudySession:
        """Stores a new path together with its sections."""
        self.session.add(session_row)
        await self.session.flush()
        for section in section_rows:
            section.session_id = session_row.id
        self.session.add_all(section_rows)
        await self.session.flush()
        return session_row

    async def get(self, session_id: UUID, user_id: UUID) -> StudySession | None:
        return await self._one_or_none(
            select(StudySession).where(
                StudySession.id == session_id, StudySession.user_id == user_id
            )
        )

    async def sections(self, session_id: UUID) -> list[StudySessionSection]:
        rows = await self.session.execute(
            select(StudySessionSection)
            .where(StudySessionSection.session_id == session_id)
            .order_by(StudySessionSection.position)
        )
        return list(rows.scalars())

    async def flush(self) -> None:
        await self.session.flush()

    async def course_name(self, course_id: UUID) -> str:
        return (await self.session.scalar(select(Course.name).where(Course.id == course_id))) or ""

    async def list_open(self, user_id: UUID) -> list[StudySession]:
        """The sessions to resume, the most recently used first."""
        rows = await self.session.execute(
            select(StudySession)
            .where(StudySession.user_id == user_id, StudySession.state.in_(OPEN_STATES))
            .order_by(StudySession.updated_at.desc())
        )
        return list(rows.scalars())

    async def abandon_open(self, user_id: UUID, course_id: UUID, at: datetime) -> None:
        """Keeps one open session per student and course: a new one replaces it."""
        await self.session.execute(
            update(StudySession)
            .where(
                StudySession.user_id == user_id,
                StudySession.course_id == course_id,
                StudySession.state.in_(OPEN_STATES),
            )
            .values(state="abandoned", ended_at=at)
        )
        await self.session.flush()

    async def add_active_seconds(self, session_id: UUID, user_id: UUID, seconds: int) -> None:
        """Heartbeat time while the session page is open (her own, open sessions only)."""
        await self.session.execute(
            update(StudySession)
            .where(
                StudySession.id == session_id,
                StudySession.user_id == user_id,
                StudySession.state.in_(OPEN_STATES),
            )
            .values(active_seconds=func.least(StudySession.active_seconds + seconds, MAX_SECONDS))
        )
