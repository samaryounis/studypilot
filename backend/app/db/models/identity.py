"""Identity tables (spec §7.1): profiles, courses, course_members."""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Profile(TimestampMixin, Base):
    __tablename__ = "profiles"
    __table_args__ = (
        CheckConstraint("language IN ('en', 'ar')", name="language"),
        CheckConstraint("daily_goal_minutes BETWEEN 0 AND 1440", name="daily_goal_minutes"),
    )

    # Not generated here: it is the auth provider's user id (Supabase later).
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(80), nullable=False)
    avatar_url: Mapped[str | None] = mapped_column(String(500))
    timezone: Mapped[str] = mapped_column(String(64), server_default="Africa/Cairo", nullable=False)
    language: Mapped[str] = mapped_column(String(2), server_default="en", nullable=False)
    daily_goal_minutes: Mapped[int] = mapped_column(Integer, server_default="60", nullable=False)
    notification_prefs: Mapped[dict] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb"), nullable=False
    )
    can_create_course: Mapped[bool] = mapped_column(
        Boolean, server_default=text("false"), nullable=False
    )


class Course(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "courses"

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    code: Mapped[str | None] = mapped_column(String(40))
    term: Mapped[str | None] = mapped_column(String(40))
    color: Mapped[str | None] = mapped_column(String(20))
    invite_code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="SET NULL")
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CourseMember(Base):
    """Membership is the root of every permission check."""

    __tablename__ = "course_members"
    __table_args__ = (
        CheckConstraint("role IN ('student', 'admin')", name="role"),
        Index("ix_course_members_user_id", "user_id"),
    )

    course_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), primary_key=True
    )
    role: Mapped[str] = mapped_column(String(10), nullable=False)
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AllowedUser(Base):
    """An email that may use the app, added by a site admin on the Admin page.
    (Admins themselves come from ADMIN_EMAILS.) Removing the row removes access
    but keeps the person's data, so adding them back restores everything."""

    __tablename__ = "allowed_users"

    email: Mapped[str] = mapped_column(String(254), primary_key=True)  # lowercase
    added_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class InviteCode(Base):
    """The code that lets people sign up on their own (the link the site admin
    shares). One is live at a time: a new code, or turning sign-up off, marks
    the old one revoked."""

    __tablename__ = "invite_codes"

    code: Mapped[str] = mapped_column(String(32), primary_key=True)  # uppercase
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
