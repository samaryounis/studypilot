"""Study time (spec §5.6, F16): the minutes the student actually studied.
Study sessions (spec §5.4, F9): Study Partner Mode's path and where it is.

The study pages send a heartbeat every 30 seconds while the tab is visible
and the student did something in the last 2 minutes. Each heartbeat adds its
seconds to one row per student, course and local day. Time on a page outside
any course (none yet) goes in the row with no course.

Everything else the stats page shows (answers, quizzes, exams, reviews) is
counted straight from the tables that already record it, so history from
before this table existed still shows up.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

DAY_SECONDS = 24 * 60 * 60


class StudyTime(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "study_time"
    __table_args__ = (
        CheckConstraint(f"seconds BETWEEN 0 AND {DAY_SECONDS}", name="seconds"),
        # One row per course and day; NULL course ids are not equal in a plain
        # unique index, so the day's time outside a course has its own.
        Index(
            "uq_study_time_course_day",
            "user_id",
            "course_id",
            "local_date",
            unique=True,
            postgresql_where=text("course_id IS NOT NULL"),
        ),
        Index(
            "uq_study_time_day_no_course",
            "user_id",
            "local_date",
            unique=True,
            postgresql_where=text("course_id IS NULL"),
        ),
        Index("ix_study_time_user_date", "user_id", "local_date"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    course_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE")
    )
    local_date: Mapped[date] = mapped_column(Date, nullable=False)  # the student's own day
    seconds: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    last_beat_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


OPEN_STATES = ("reading", "quizzing")


class StudySession(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One "I'm studying X now": the path, which section the student is on and
    what she is doing there. Reading a section, then its quiz; "done" once the
    path is finished or she ends it (with its summary); "abandoned" when she
    starts another session in the same course. Everything lives here, so a
    refresh or a server restart never loses her place."""

    __tablename__ = "study_sessions"
    __table_args__ = (
        CheckConstraint("state IN ('reading', 'quizzing', 'done', 'abandoned')", name="state"),
        CheckConstraint("active_seconds >= 0", name="active_seconds"),
        # At most one open session per student and course.
        Index(
            "uq_study_sessions_open_course",
            "user_id",
            "course_id",
            unique=True,
            postgresql_where=text("state IN ('reading', 'quizzing')"),
        ),
        Index("ix_study_sessions_user_id", "user_id"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    course_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    topic_hint: Mapped[str | None] = mapped_column(String(200))  # what she asked for
    state: Mapped[str] = mapped_column(String(10), nullable=False, server_default="reading")
    current_position: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    why_this_order: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    active_seconds: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    summary: Mapped[dict | None] = mapped_column(JSONB)  # once done
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class StudySessionSection(UUIDPrimaryKeyMixin, Base):
    """One step of a session's path: a few consecutive slides of one topic's
    file. The roadmap is simplified (a topic is a run of slides in one file),
    so a section is a slide range here rather than a row of its own. The
    topic's name is kept in case the class admin renames, merges or deletes
    the topic later."""

    __tablename__ = "study_session_sections"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'reading', 'quizzing', 'completed')", name="status"),
        CheckConstraint("page_from <= page_to", name="page_range"),
        CheckConstraint("part BETWEEN 1 AND parts", name="part"),
        UniqueConstraint("session_id", "position"),
    )

    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("study_sessions.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)  # 1, 2… in the path
    topic_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("topics.id", ondelete="SET NULL")
    )
    topic_name: Mapped[str] = mapped_column(String(120), nullable=False)
    part: Mapped[int] = mapped_column(Integer, nullable=False)  # of the topic's sections
    parts: Mapped[int] = mapped_column(Integer, nullable=False)
    material_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("materials.id", ondelete="CASCADE"), nullable=False
    )
    page_from: Mapped[int] = mapped_column(Integer, nullable=False)
    page_to: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False, server_default="pending")
    quiz_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("quizzes.id", ondelete="SET NULL")
    )
    score: Mapped[float | None] = mapped_column(Float)  # its quiz's, once completed
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
