"""Study plans (spec §4.10, F15): a day-by-day plan until an exam, made by
code from the roadmap and the student's mastery (app.domain.study_planner).
One active plan per student and course; making a new one archives the old.
Items keep their topic's name as it was, so a plan still reads well if the
topic is renamed or removed later.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class StudyPlan(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "study_plans"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'archived')", name="status"),
        CheckConstraint("coverage_pct BETWEEN 0 AND 100", name="coverage_pct"),
        Index(
            "uq_study_plans_one_active",
            "user_id",
            "course_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    course_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    # The exam picked from the student's events, if it was; its date moves the plan's.
    exam_event_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("events.id", ondelete="SET NULL")
    )
    exam_date: Mapped[date] = mapped_column(Date, nullable=False)
    minutes_by_weekday: Mapped[dict] = mapped_column(JSONB, nullable=False)  # {"mon": 60, …}
    status: Mapped[str] = mapped_column(String(8), nullable=False, server_default="active")
    overloaded: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    coverage_pct: Mapped[int] = mapped_column(Integer, nullable=False, server_default="100")
    overview_text: Mapped[str] = mapped_column(Text, nullable=False, server_default="")


class StudyPlanItem(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "study_plan_items"
    __table_args__ = (
        CheckConstraint("item_type IN ('learn', 'review', 'mock_exam')", name="item_type"),
        CheckConstraint("planned_minutes > 0", name="planned_minutes"),
        Index("ix_study_plan_items_plan_date", "plan_id", "plan_date", "position"),
    )

    plan_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("study_plans.id", ondelete="CASCADE"), nullable=False
    )
    plan_date: Mapped[date] = mapped_column(Date, nullable=False)
    item_type: Mapped[str] = mapped_column(String(9), nullable=False)
    topic_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("topics.id", ondelete="SET NULL")
    )
    title: Mapped[str] = mapped_column(String(120), nullable=False)  # the topic's name then
    planned_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)  # order within the day
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
