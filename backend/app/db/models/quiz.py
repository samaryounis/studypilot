"""Question bank (shared per course) and quizzes/attempts (personal).

MVP: a quiz covers a material's page range. topic/section links from the
spec arrive with the roadmap, as new nullable columns.
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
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
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Question(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Shared by the class: generated once, reused for every student. Except
    questions written in the style of a student's past paper (past_paper_id
    set): those are that student's, for exams like the paper only."""

    __tablename__ = "questions"
    __table_args__ = (
        CheckConstraint("type IN ('mcq', 'short', 'true_false', 'multi')", name="type"),
        CheckConstraint("difficulty IN ('easy', 'medium', 'hard')", name="difficulty"),
        CheckConstraint("status IN ('active', 'flagged', 'retired')", name="status"),
        Index("ix_questions_chunk_id", "chunk_id"),
        Index(
            "ix_questions_past_paper_slot",
            "past_paper_id",
            "paper_slot",
            postgresql_where=text("past_paper_id IS NOT NULL"),
        ),
    )

    course_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    # The grounding slide. SET NULL keeps students' answer history if it goes.
    chunk_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("chunks.id", ondelete="SET NULL")
    )
    type: Mapped[str] = mapped_column(String(10), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(6), nullable=False, server_default="medium")
    question: Mapped[str] = mapped_column(Text, nullable=False)
    options: Mapped[list | None] = mapped_column(JSONB)  # mcq / true_false / multi
    correct_index: Mapped[int | None] = mapped_column(Integer)
    correct_indexes: Mapped[list[int] | None] = mapped_column(ARRAY(Integer))  # multi
    reference_answer: Mapped[str] = mapped_column(Text, nullable=False)
    key_points: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    explanation: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    status: Mapped[str] = mapped_column(String(8), nullable=False, server_default="active")
    flag_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    model: Mapped[str | None] = mapped_column(String(120))
    prompt_version: Mapped[str | None] = mapped_column(String(60))
    # Written like question paper_slot (0-based) of this past paper. When the
    # paper is deleted its questions are retired first, then this goes NULL.
    past_paper_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("past_papers.id", ondelete="SET NULL")
    )
    paper_slot: Mapped[int | None] = mapped_column(Integer)


class Quiz(UUIDPrimaryKeyMixin, Base):
    """A set of questions served to one student."""

    __tablename__ = "quizzes"
    __table_args__ = (
        CheckConstraint("status IN ('in_progress', 'finished')", name="status"),
        CheckConstraint("source IN ('adhoc', 'session')", name="source"),
        Index("ix_quizzes_user_id", "user_id"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    course_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    material_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("materials.id", ondelete="SET NULL")
    )
    # Every file the quiz covers (material_id is also set when there is one).
    material_ids: Mapped[list[uuid.UUID]] = mapped_column(
        ARRAY(UUID(as_uuid=True)), nullable=False, server_default="{}"
    )
    page_from: Mapped[int | None] = mapped_column(Integer)
    page_to: Mapped[int | None] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(String(8), nullable=False, server_default="adhoc")
    status: Mapped[str] = mapped_column(String(12), nullable=False, server_default="in_progress")
    score: Mapped[float | None] = mapped_column(Float)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Timed quizzes only: the limit chosen, and when the quiz ends (extra time
    # moves it later).
    time_limit_sec: Mapped[int | None] = mapped_column(Integer)
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class QuizItem(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "quiz_items"
    __table_args__ = (
        UniqueConstraint("quiz_id", "position", name="uq_quiz_items_quiz_position"),
        CheckConstraint("status IN ('pending', 'answered')", name="status"),
    )

    quiz_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("questions.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(8), nullable=False, server_default="pending")


class Attempt(UUIDPrimaryKeyMixin, Base):
    """One graded answer: the history behind scores (and later mastery)."""

    __tablename__ = "attempts"
    __table_args__ = (
        CheckConstraint("context IN ('quiz', 'exam', 'review')", name="context"),
        CheckConstraint("verdict IN ('correct', 'partially_correct', 'wrong')", name="verdict"),
        CheckConstraint("graded_by IN ('code', 'llm')", name="graded_by"),
        CheckConstraint("score >= 0 AND score <= 1", name="score"),
        Index("ix_attempts_user_question", "user_id", "question_id"),
        UniqueConstraint("quiz_item_id", name="uq_attempts_quiz_item_id"),
        UniqueConstraint("exam_item_id", name="uq_attempts_exam_item_id"),
        CheckConstraint("quiz_item_id IS NULL OR exam_item_id IS NULL", name="one_item"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("questions.id", ondelete="CASCADE"), nullable=False
    )
    context: Mapped[str] = mapped_column(String(6), nullable=False, server_default="quiz")
    quiz_item_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("quiz_items.id", ondelete="SET NULL")
    )
    exam_item_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("exam_items.id", ondelete="SET NULL")
    )
    answer_text: Mapped[str | None] = mapped_column(Text)
    selected_index: Mapped[int | None] = mapped_column(Integer)
    selected_indexes: Mapped[list[int] | None] = mapped_column(ARRAY(Integer))  # multi
    verdict: Mapped[str] = mapped_column(String(17), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    matched_key_points: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    missing_key_points: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    graded_by: Mapped[str] = mapped_column(String(4), nullable=False)
    time_spent_sec: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
