"""The AI usage log (spec §7 llm_usage, §10.4; plan §6 ops.py).

One row per call to a model: who asked, what for (the feature), which model,
the tokens it used, an estimated cost and how long it took. Append-only: rows
are never updated. The site admin's usage page reads it. Deleting an account
deletes its rows; deleting a course only forgets the course.
"""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, Numeric, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPrimaryKeyMixin

# What a call was for (spec §7 llm_usage, plus past papers and the planner,
# built later). "ask": the site admin's search page (POST /ask). "embed":
# turning text into numbers for search, on upload and on every search.
FEATURES = (
    "chat", "ask", "quiz_gen", "grade", "flashcards", "roadmap", "summary", "paper", "planner",
    "embed",
)  # fmt: skip


class LLMUsage(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "llm_usage"
    __table_args__ = (
        CheckConstraint(f"feature IN ({', '.join(repr(f) for f in FEATURES)})", name="feature"),
        CheckConstraint(
            "input_tokens >= 0 AND output_tokens >= 0 AND latency_ms >= 0", name="counts"
        ),
        Index("ix_llm_usage_created_at", "created_at"),
        Index("ix_llm_usage_user_created_at", "user_id", "created_at"),
    )

    # None: work nobody asked for, such as catching up after a restart.
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE")
    )
    course_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("courses.id", ondelete="SET NULL")
    )
    feature: Mapped[str] = mapped_column(String(20), nullable=False)
    model: Mapped[str] = mapped_column(String(100), nullable=False)  # the one that answered
    prompt_version: Mapped[str | None] = mapped_column(String(100))  # None for embeddings
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False)
    # US dollars, from AI_PRICES; None when no price is set for the model.
    cost_estimate: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
