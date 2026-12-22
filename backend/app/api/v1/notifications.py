"""The notification bell (spec §6.11)."""

from uuid import UUID

from fastapi import APIRouter, Response, status

from app.api.deps import ServicesDep, UserDep
from app.schemas.planner import NotificationCountOut, NotificationOut

router = APIRouter(prefix="/notifications", tags=["notifications"])
NO_CONTENT = status.HTTP_204_NO_CONTENT


@router.get("", response_model=list[NotificationOut])
async def list_notifications(user: UserDep, services: ServicesDep, unread_only: bool = False):
    """The newest 30."""
    return await services.notifications.list(user.id, unread_only)


@router.get("/count", response_model=NotificationCountOut)
async def unread_count(user: UserDep, services: ServicesDep):
    return await services.notifications.unread_count(user.id)


@router.post("/read-all", status_code=NO_CONTENT)
async def read_all(user: UserDep, services: ServicesDep) -> Response:
    await services.notifications.mark_all_read(user.id)
    return Response(status_code=NO_CONTENT)


@router.post("/{notification_id}/read", status_code=NO_CONTENT)
async def read_one(notification_id: UUID, user: UserDep, services: ServicesDep) -> Response:
    await services.notifications.mark_read(user.id, notification_id)
    return Response(status_code=NO_CONTENT)
