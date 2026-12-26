"""UsageRepository (plan §7.19): the AI usage log, llm_usage.

Rows are only ever added (one per call to a model) and summed for the site
admin's usage page.
"""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select

from app.db.models import LLMUsage, Profile
from app.repositories.base import BaseRepository


@dataclass(frozen=True)
class UsageTotal:
    """One person's calls for one feature on one model, in a period."""

    user_id: UUID | None  # None: work nobody asked for
    display_name: str | None
    feature: str
    model: str
    calls: int
    input_tokens: int
    output_tokens: int
    cost: Decimal | None  # None when none of the calls had a price
    last_at: datetime


class UsageRepository(BaseRepository):
    async def record(
        self,
        *,
        user_id: UUID | None,
        course_id: UUID | None,
        feature: str,
        model: str,
        prompt_version: str | None,
        input_tokens: int,
        output_tokens: int,
        cost_estimate: Decimal | None,
        latency_ms: int,
        at: datetime,
    ) -> None:
        self.session.add(
            LLMUsage(
                user_id=user_id,
                course_id=course_id,
                feature=feature,
                model=model,
                prompt_version=prompt_version,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cost_estimate=cost_estimate,
                latency_ms=latency_ms,
                created_at=at,
            )
        )
        await self.session.flush()

    async def usage_by_user(
        self, course_id: UUID | None, since: datetime, until: datetime
    ) -> list[UsageTotal]:
        """The calls from `since` up to `until`, summed per person, feature
        and model; course_id: only that course's (None: every call)."""
        query = (
            select(
                LLMUsage.user_id,
                Profile.display_name,
                LLMUsage.feature,
                LLMUsage.model,
                func.count(),
                func.sum(LLMUsage.input_tokens),
                func.sum(LLMUsage.output_tokens),
                func.sum(LLMUsage.cost_estimate),
                func.max(LLMUsage.created_at),
            )
            .outerjoin(Profile, Profile.id == LLMUsage.user_id)
            .where(LLMUsage.created_at >= since, LLMUsage.created_at <= until)
            .group_by(LLMUsage.user_id, Profile.display_name, LLMUsage.feature, LLMUsage.model)
        )
        if course_id is not None:
            query = query.where(LLMUsage.course_id == course_id)
        return [UsageTotal(*row) for row in await self.session.execute(query)]
