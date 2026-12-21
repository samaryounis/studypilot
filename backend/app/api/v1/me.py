from fastapi import APIRouter

from app.api.deps import ServicesDep, UserDep
from app.schemas.me import MeOut, MeUpdate
from app.schemas.progress import StreakOut

router = APIRouter(prefix="/me", tags=["me"])


@router.get("", response_model=MeOut)
async def get_me(user: UserDep, services: ServicesDep) -> MeOut:
    return await services.profile.get_me(user)


@router.patch("", response_model=MeOut)
async def patch_me(body: MeUpdate, user: UserDep, services: ServicesDep) -> MeOut:
    return await services.profile.update_me(user, body)


@router.get("/streak", response_model=StreakOut)
async def get_streak(user: UserDep, services: ServicesDep) -> StreakOut:
    return await services.progress.streak(user.id)
