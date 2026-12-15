"""Identity tables (spec §7.1). Phase 0 has only profiles; courses and
course_members arrive in Phase 1."""

import uuid

from sqlalchemy import Boolean, CheckConstraint, Integer, String, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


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
