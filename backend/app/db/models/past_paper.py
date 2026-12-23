"""Past papers: a student's old exam from the course's doctor (a PDF or
photos of its pages), read by the AI so new exams can be written like it.

Private to the student who uploaded it (not shared with the course). Reading
keeps the paper's choice questions as "slots": for each one, the question as
printed, the idea it tests and how it asks. New questions are then written
per slot, from the course's slides, and saved to the bank with the paper's
id and the slot's number (see Question.past_paper_id).
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class PastPaper(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "past_papers"
    __table_args__ = (
        # reading: the AI reads the pages; writing: the first questions are
        # being written (or the files are checked again); ready: an exam can
        # start; failed: see error.
        CheckConstraint("status IN ('reading', 'writing', 'ready', 'failed')", name="status"),
        Index("ix_past_papers_user_course", "user_id", "course_id", "created_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    course_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(8), nullable=False, server_default="reading")
    error: Mapped[str | None] = mapped_column(Text)
    # The pages as stored: [{"path", "mime", "size"}], in page order.
    files: Mapped[list] = mapped_column(JSONB, nullable=False)
    file_name: Mapped[str] = mapped_column(String(200), nullable=False)  # the first file's
    # What the AI read. title, duration and marks only when printed.
    title: Mapped[str | None] = mapped_column(String(200))
    duration_minutes: Mapped[int | None] = mapped_column(Integer)
    total_marks: Mapped[float | None] = mapped_column(Float)
    style: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    other_questions: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    # The slots, in the paper's order: [{"number", "type", "question",
    # "options", "marks", "idea", "pattern", "missing"}]. missing: the
    # course's files don't cover the idea (checked again on request).
    questions: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    model: Mapped[str | None] = mapped_column(String(120))
    prompt_version: Mapped[str | None] = mapped_column(String(60))
