"""Statistics and study time (spec §6.14, F16). Dates are the student's own
local days; a range defaults to the last 30 days and ends today at the latest."""

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status

from app.api.deps import ServicesDep, UserDep
from app.schemas.progress import StreakOut
from app.schemas.stats import ActivityDayOut, HeartbeatIn, StatsOverviewOut, WeakTopicOut
from app.services.stats_service import WEAK_LIMIT

router = APIRouter(prefix="/stats", tags=["stats"])

From = Annotated[date | None, Query(alias="from")]
To = Annotated[date | None, Query(alias="to")]


@router.post("/heartbeat", status_code=status.HTTP_204_NO_CONTENT)
async def heartbeat(body: HeartbeatIn, user: UserDep, services: ServicesDep) -> None:
    """Sent every 30 seconds by a study page while it is visible and in use."""
    await services.stats.heartbeat(user.id, body)


@router.get("/streak", response_model=StreakOut)
async def get_streak(user: UserDep, services: ServicesDep) -> StreakOut:
    return await services.stats.streak(user.id)


@router.get("/activity", response_model=list[ActivityDayOut])
async def get_activity(
    user: UserDep,
    services: ServicesDep,
    start: From = None,
    end: To = None,
    course_id: UUID | None = None,
) -> list[ActivityDayOut]:
    """One entry per day, oldest first."""
    return await services.stats.activity(user.id, start, end, course_id)


@router.get("/overview", response_model=StatsOverviewOut)
async def get_overview(
    user: UserDep,
    services: ServicesDep,
    start: From = None,
    end: To = None,
    course_id: UUID | None = None,
) -> StatsOverviewOut:
    return await services.stats.overview(user.id, course_id, start, end)


@router.get("/weak-topics", response_model=list[WeakTopicOut])
async def get_weak_topics(
    user: UserDep,
    services: ServicesDep,
    course_id: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=20)] = WEAK_LIMIT,
) -> list[WeakTopicOut]:
    return await services.stats.weak_topics(user.id, course_id, limit)
