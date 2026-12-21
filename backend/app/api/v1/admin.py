from fastapi import APIRouter, Response, status

from app.api.deps import ServicesDep, UserDep
from app.schemas.admin import AccessGrantedOut, AllowedUserCreate, AllowedUserOut, PasswordResetOut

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
