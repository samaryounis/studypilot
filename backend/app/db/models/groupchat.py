"""Group chat summaries (spec §4.12, F6): exported class group chats, the
summaries made from them, the items found in them (deadlines, action items,
announcements), and each student's own decision on each item.

A student keeps a few chats side by side (say the batch's WhatsApp group
and its Telegram group); one summary reads all of them.

A batch group talks about every course, so imports and summaries belong to
the student who made them, not to a course; each item names the course it
is about, when one of the student's courses fits. (The first version kept
them per course: old rows still have course_id.)

Privacy: phone numbers and emails are removed before anything is stored; the
imported messages are deleted after 30 days (expires_at) or when the
student deletes them. Summaries stay: they hold no personal details."""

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
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ChatImport(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "chat_imports"
    __table_args__ = (
        Index("ix_chat_imports_user_created", "imported_by", "created_at"),
        Index("ix_chat_imports_expires", "expires_at"),
    )

    course_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE")
    )
    imported_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    detected_format: Mapped[str] = mapped_column(String(20), nullable=False)
    # The group's name from the export or its file name; "" when unknown.
    name: Mapped[str] = mapped_column(String(120), nullable=False, server_default="")
    # [{"at": iso, "author": str, "text": str}], already without phones/emails.
    messages: Mapped[list] = mapped_column(JSONB, nullable=False)
    message_count: Mapped[int] = mapped_column(Integer, nullable=False)
    first_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ChatSummary(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "chat_summaries"
    __table_args__ = (
        CheckConstraint("days IN (1, 2, 3, 7, 14, 30)", name="days"),
        Index("ix_chat_summaries_user_created", "created_by", "created_at"),
    )

    course_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE")
    )
    # Only the first versions set it: they read a single chat.
    import_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("chat_imports.id", ondelete="SET NULL")
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    days: Mapped[int] = mapped_column(Integer, nullable=False)
    range_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    range_to: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    message_count: Mapped[int] = mapped_column(Integer, nullable=False)
    # How many of the student's chats had messages in the range.
    chat_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    short_summary: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str | None] = mapped_column(String(60))
    prompt_version: Mapped[str | None] = mapped_column(String(60))


class ChatSummaryItem(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "chat_summary_items"
    __table_args__ = (
        CheckConstraint("kind IN ('deadline', 'action', 'announcement')", name="kind"),
        CheckConstraint("confidence IN ('high', 'medium', 'low')", name="confidence"),
        Index("ix_chat_summary_items_summary", "summary_id", "position"),
    )

    summary_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("chat_summaries.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(12), nullable=False)
    # The student's course this item is about, when one fits.
    course_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("courses.id", ondelete="SET NULL")
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    event_type: Mapped[str | None] = mapped_column(String(10))  # deadlines only
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    all_day: Mapped[bool | None] = mapped_column(Boolean)
    assignee: Mapped[str | None] = mapped_column(String(100))  # action items
    author: Mapped[str | None] = mapped_column(String(100))  # announcements
    confidence: Mapped[str] = mapped_column(String(6), nullable=False, server_default="high")
    evidence: Mapped[str | None] = mapped_column(Text)
    message_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ChatSummaryItemState(Base):
    """One student's decision on one item: added to the planner, or dismissed."""

    __tablename__ = "chat_summary_item_states"
    __table_args__ = (CheckConstraint("state IN ('accepted', 'dismissed')", name="state"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), primary_key=True
    )
    item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("chat_summary_items.id", ondelete="CASCADE"),
        primary_key=True,
    )
    state: Mapped[str] = mapped_column(String(10), nullable=False)
    event_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("events.id", ondelete="SET NULL")
    )
    task_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tasks.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
