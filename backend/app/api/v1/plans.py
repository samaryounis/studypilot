"""Study plans (spec §6.11). Made by code, so every call answers at once.
GET /study-plans/active answers null when the course has no plan yet."""

from uuid import UUID

from fastapi import APIRouter, status

from app.api.deps import ServicesDep, UserDep
from app.schemas.plan import (
    PlanCreate,
    PlanItemOut,
    PlanItemUpdate,
    PlanOut,
    RegenerateRequest,
    TodayPlanOut,
)

router = APIRouter(prefix="/study-plans", tags=["study-plans"])


@router.post("", response_model=PlanOut, status_code=status.HTTP_201_CREATED)
async def create_plan(body: PlanCreate, user: UserDep, services: ServicesDep) -> PlanOut:
    return await services.plans.create(user.id, body)


@router.get("/active", response_model=PlanOut | None)
async def get_active_plan(course_id: UUID, user: UserDep, services: ServicesDep) -> PlanOut | None:
    return await services.plans.get_active(user.id, course_id)


@router.get("/today", response_model=list[TodayPlanOut])
async def todays_plan(user: UserDep, services: ServicesDep) -> list[TodayPlanOut]:
    """Today's items in each course's plan, for the home page."""
    return await services.plans.today(user.id)


@router.patch("/items/{item_id}", response_model=PlanItemOut)
async def patch_plan_item(
    item_id: UUID, body: PlanItemUpdate, user: UserDep, services: ServicesDep
) -> PlanItemOut:
    return await services.plans.update_item(user.id, item_id, body)


@router.post("/{plan_id}/regenerate", response_model=PlanOut)
async def regenerate_plan(
    plan_id: UUID, body: RegenerateRequest, user: UserDep, services: ServicesDep
) -> PlanOut:
    return await services.plans.regenerate(user.id, plan_id, body)


@router.delete("/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_plan(plan_id: UUID, user: UserDep, services: ServicesDep) -> None:
    await services.plans.delete(user.id, plan_id)
