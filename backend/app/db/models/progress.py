"""Study time (spec §5.6, F16): the minutes the student actually studied.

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

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPrimaryKeyMixin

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
