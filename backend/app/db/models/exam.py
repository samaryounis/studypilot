"""Mock exams (spec §4.9, F14): one timed sitting of a set of questions.

Each item keeps a copy of its question (question_snapshot), so a past exam
never changes when the bank's question is edited or deleted. Answers save
on the items while the exam runs; submitting grades them all at once (choice
questions, graded by code) and stores an attempt per answered item, as a
quiz does, so mastery and review learn from exams too.
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPrimaryKeyMixin


class Exam(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "exams"
    __table_args__ = (
        CheckConstraint("status IN ('in_progress', 'graded')", name="status"),
        CheckConstraint("ended_by IN ('student', 'time')", name="ended_by"),
        CheckConstraint("duration_minutes BETWEEN 1 AND 600", name="duration"),
        Index("ix_exams_user_course_started", "user_id", "course_id", "started_at"),
        # The minute loop looks for running exams whose time is up.
        Index("ix_exams_running_ends", "ends_at", postgresql_where=text("status = 'in_progress'")),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    course_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    # What the student asked for: questions per type, and the parts chosen
    # (topics, and files without topics); empty lists mean the whole course.
    type_counts: Mapped[dict] = mapped_column(JSONB, nullable=False)
    topic_ids: Mapped[list[uuid.UUID]] = mapped_column(
        ARRAY(UUID(as_uuid=True)), nullable=False, server_default="{}"
    )
    material_ids: Mapped[list[uuid.UUID]] = mapped_column(
        ARRAY(UUID(as_uuid=True)), nullable=False, server_default="{}"
    )
    status: Mapped[str] = mapped_column(String(12), nullable=False, server_default="in_progress")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_by: Mapped[str | None] = mapped_column(String(7))  # the student, or the time
    score: Mapped[float | None] = mapped_column(Float)  # points: one per question
    max_score: Mapped[int] = mapped_column(Integer, nullable=False)
    # An exam like a past paper: the paper, and its title as it was (kept
    # when the paper is deleted).
    past_paper_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("past_papers.id", ondelete="SET NULL")
    )
    paper_title: Mapped[str | None] = mapped_column(String(200))


class ExamItem(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "exam_items"
    __table_args__ = (
        UniqueConstraint("exam_id", "position", name="uq_exam_items_exam_position"),
        CheckConstraint("verdict IN ('correct', 'partially_correct', 'wrong')", name="verdict"),
        CheckConstraint("score >= 0 AND score <= 1", name="score"),
    )

    exam_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("exams.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    # The bank's question; SET NULL keeps the exam (it has its own copy).
    question_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("questions.id", ondelete="SET NULL")
    )
    # The part it was picked for, for the per-topic results. The name is a
    # copy (the file's name when the file has no topics), so results still
    # read after the roadmap changes.
    topic_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("topics.id", ondelete="SET NULL")
    )
    topic_name: Mapped[str] = mapped_column(String(160), nullable=False)
    question_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)
    selected_index: Mapped[int | None] = mapped_column(Integer)
    selected_indexes: Mapped[list[int] | None] = mapped_column(ARRAY(Integer))  # multi
    flagged: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verdict: Mapped[str | None] = mapped_column(String(17))
    score: Mapped[float | None] = mapped_column(Float)
    explanation: Mapped[str | None] = mapped_column(Text)
