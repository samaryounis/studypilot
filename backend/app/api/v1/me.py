from fastapi import APIRouter, Response, status

from app.api.deps import ServicesDep, UserDep
from app.schemas.access import UsageOut
from app.schemas.me import AccountDeleteIn, DataExportOut, MeOut, MeUpdate
from app.schemas.progress import StreakOut

router = APIRouter(prefix="/me", tags=["me"])


@router.get("", response_model=MeOut)
async def get_me(user: UserDep, services: ServicesDep) -> MeOut:
    return await services.profile.get_me(user)


@router.patch("", response_model=MeOut)
async def patch_me(body: MeUpdate, user: UserDep, services: ServicesDep) -> MeOut:
    return await services.profile.update_me(user, body)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def delete_me(body: AccountDeleteIn, user: UserDep, services: ServicesDep) -> None:
    """Delete my account and my data (body: {"confirm": true}). Courses shared
    with others stay. Can't be undone."""
    await services.profile.delete_account(user)


@router.get("/export", response_model=DataExportOut)
async def export_me(user: UserDep, services: ServicesDep, response: Response) -> DataExportOut:
    """All my data as one JSON file."""
    data = await services.profile.export_data(user)
    name = f"studypilot-data-{data.exported_at.date().isoformat()}.json"
    response.headers["Content-Disposition"] = f'attachment; filename="{name}"'
    return data


@router.get("/streak", response_model=StreakOut)
async def get_streak(user: UserDep, services: ServicesDep) -> StreakOut:
    """The header's streak: the same as GET /stats/streak."""
    return await services.stats.streak(user.id)


@router.get("/usage", response_model=UsageOut)
async def get_usage(user: UserDep, services: ServicesDep) -> UsageOut:
    """Today's questions and quizzes against the daily limits."""
    return await services.usage.today(user)
