from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.api.deps import ServicesDep, UserDep
from app.schemas.access import InviteOut
from app.schemas.admin import (
    AccessGrantedOut,
    AllowedUserCreate,
    AllowedUserOut,
    PasswordResetOut,
    UsageReportOut,
)

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/users", response_model=list[AllowedUserOut])
async def list_users(user: UserDep, services: ServicesDep) -> list[AllowedUserOut]:
    return await services.admin.list_users(user)


@router.post("/users", response_model=AccessGrantedOut, status_code=status.HTTP_201_CREATED)
async def add_user(
    body: AllowedUserCreate, user: UserDep, services: ServicesDep
) -> AccessGrantedOut:
    return await services.admin.add_user(user, body)


@router.post("/users/{email}/reset-password", response_model=PasswordResetOut)
async def reset_password(email: str, user: UserDep, services: ServicesDep) -> PasswordResetOut:
    return await services.admin.reset_password(user, email)


@router.delete("/users/{email}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_user(email: str, user: UserDep, services: ServicesDep) -> Response:
    await services.admin.remove_user(user, email)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/usage", response_model=UsageReportOut)
async def usage(
    user: UserDep, services: ServicesDep, days: Annotated[int, Query(ge=1, le=90)] = 7
) -> UsageReportOut:
    """Who used the AI how much: the last `days` days, today included."""
    return await services.admin.usage(user, days)


@router.get("/invite", response_model=InviteOut)
async def get_invite(user: UserDep, services: ServicesDep) -> InviteOut:
    return await services.signup.invite(user)


@router.post("/invite", response_model=InviteOut)
async def new_invite(user: UserDep, services: ServicesDep) -> InviteOut:
    """A new code for the sign-up link; the old link stops working."""
    return await services.signup.new_invite(user)


@router.delete("/invite", response_model=InviteOut)
async def stop_invite(user: UserDep, services: ServicesDep) -> InviteOut:
    """Sign-up off: no code works until a new one is made."""
    return await services.signup.stop_invites(user)
