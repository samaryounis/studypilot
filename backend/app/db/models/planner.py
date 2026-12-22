"""Events, tasks, reminders and the notification bell (spec §4.3, §4.13).

For now every event and task is one student's own. Course-wide events (an
admin posting the midterm date for the class) need classmates to join a
course, which comes later; the course link is already here for that."""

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
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

EVENT_TYPES = ("quiz", "project", "assignment", "deadline", "exam", "other")
SOURCES = ("manual", "chat", "summary")


def _user_fk() -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )


def _course_fk() -> Mapped[uuid.UUID | None]:
    return mapped_column(UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE"))


class Event(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint(
            "event_type IN ('quiz', 'project', 'assignment', 'deadline', 'exam', 'other')",
            name="event_type",
        ),
        CheckConstraint("source IN ('manual', 'chat', 'summary')", name="source"),
        Index("ix_events_user_starts", "user_id", "starts_at"),
    )

    user_id: Mapped[uuid.UUID] = _user_fk()
    course_id: Mapped[uuid.UUID | None] = _course_fk()
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    event_type: Mapped[str] = mapped_column(String(10), nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # All day: starts_at is the start of that day in the student's time zone.
    all_day: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    notes: Mapped[str | None] = mapped_column(Text)
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source: Mapped[str] = mapped_column(String(10), nullable=False, server_default="manual")


class Task(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "tasks"
    __table_args__ = (
        CheckConstraint("source IN ('manual', 'chat', 'summary')", name="source"),
        Index("ix_tasks_user_due", "user_id", "due_at"),
    )

    user_id: Mapped[uuid.UUID] = _user_fk()
    course_id: Mapped[uuid.UUID | None] = _course_fk()
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    all_day: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source: Mapped[str] = mapped_column(String(10), nullable=False, server_default="manual")


class Reminder(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "reminders"
    __table_args__ = (
        CheckConstraint(
            "(event_id IS NOT NULL AND task_id IS NULL)"
            " OR (task_id IS NOT NULL AND event_id IS NULL)",
            name="one_target",
        ),
        # What the delivery loop scans: only reminders not sent yet.
        Index("ix_reminders_pending", "remind_at", postgresql_where=text("sent_at IS NULL")),
        Index("ix_reminders_event_id", "event_id"),
        Index("ix_reminders_task_id", "task_id"),
    )

    user_id: Mapped[uuid.UUID] = _user_fk()
    event_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("events.id", ondelete="CASCADE")
    )
    task_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tasks.id", ondelete="CASCADE")
    )
    remind_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # "1 day before": kept so the reminder moves when the event's time changes.
    # None for a reminder at a fixed time.
    before_minutes: Mapped[int | None] = mapped_column(Integer)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Notification(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_user_created", "user_id", "created_at"),)

    user_id: Mapped[uuid.UUID] = _user_fk()
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str | None] = mapped_column(Text)
    link: Mapped[str | None] = mapped_column(String(300))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
