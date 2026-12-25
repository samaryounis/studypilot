"""Study plans and their day-by-day items (spec §7.14, PlanRepository)."""

from collections.abc import Sequence
from datetime import date
from uuid import UUID

from sqlalchemy import delete, func, select, update

from app.db.models import Course, StudyPlan, StudyPlanItem
from app.repositories.base import BaseRepository

ACTIVE = "active"


class PlanRepository(BaseRepository):
    async def archive_active(self, user_id: UUID, course_id: UUID) -> None:
        """Keeps one active plan per student and course."""
        await self.session.execute(
            update(StudyPlan)
            .where(
                StudyPlan.user_id == user_id,
                StudyPlan.course_id == course_id,
                StudyPlan.status == ACTIVE,
            )
            .values(status="archived")
        )

    async def add(self, plan: StudyPlan) -> StudyPlan:
        self.session.add(plan)
        await self.session.flush()
        return plan

    async def add_items(self, items: Sequence[StudyPlanItem]) -> None:
        self.session.add_all(items)
        await self.session.flush()

    async def active(self, user_id: UUID, course_id: UUID) -> StudyPlan | None:
        return await self._one_or_none(
            select(StudyPlan).where(
                StudyPlan.user_id == user_id,
                StudyPlan.course_id == course_id,
                StudyPlan.status == ACTIVE,
            )
        )

    async def get(self, plan_id: UUID, user_id: UUID) -> StudyPlan | None:
        return await self._one_or_none(
            select(StudyPlan).where(StudyPlan.id == plan_id, StudyPlan.user_id == user_id)
        )

    async def items(self, plan_id: UUID) -> list[StudyPlanItem]:
        """By day, then in the order to do them."""
        rows = await self.session.execute(
            select(StudyPlanItem)
            .where(StudyPlanItem.plan_id == plan_id)
            .order_by(StudyPlanItem.plan_date, StudyPlanItem.position)
        )
        return list(rows.scalars())

    async def item_for(
        self, item_id: UUID, user_id: UUID
    ) -> tuple[StudyPlanItem, StudyPlan] | None:
        """An item of one of the student's active plans."""
        row = (
            await self.session.execute(
                select(StudyPlanItem, StudyPlan)
                .join(StudyPlan, StudyPlan.id == StudyPlanItem.plan_id)
                .where(
                    StudyPlanItem.id == item_id,
                    StudyPlan.user_id == user_id,
                    StudyPlan.status == ACTIVE,
                )
            )
        ).first()
        return (row[0], row[1]) if row else None

    async def next_position(self, plan_id: UUID, day: date) -> int:
        """After the day's last item."""
        last = await self.session.scalar(
            select(func.max(StudyPlanItem.position)).where(
                StudyPlanItem.plan_id == plan_id, StudyPlanItem.plan_date == day
            )
        )
        return 0 if last is None else last + 1

    async def delete_undone(self, plan_id: UUID) -> None:
        """Making a plan again keeps only the ticked items."""
        await self.session.execute(
            delete(StudyPlanItem).where(
                StudyPlanItem.plan_id == plan_id, StudyPlanItem.done_at.is_(None)
            )
        )

    async def delete(self, plan: StudyPlan) -> None:
        await self.session.delete(plan)
        await self.session.flush()

    async def active_with_courses(
        self, user_id: UUID, course_ids: Sequence[UUID], from_day: date
    ) -> list[tuple[StudyPlan, Course]]:
        """The student's active plans whose exam is not past, in her courses
        that are not deleted, the nearest exam first."""
        if not course_ids:
            return []
        rows = await self.session.execute(
            select(StudyPlan, Course)
            .join(Course, Course.id == StudyPlan.course_id)
            .where(
                StudyPlan.user_id == user_id,
                StudyPlan.status == ACTIVE,
                StudyPlan.course_id.in_(course_ids),
                StudyPlan.exam_date >= from_day,
                Course.archived_at.is_(None),
            )
            .order_by(StudyPlan.exam_date, Course.name)
        )
        return [(plan, course) for plan, course in rows.all()]

    async def flush(self) -> None:
        await self.session.flush()
