"""Small functions FastAPI runs before each endpoint (dependencies)."""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import Clock
from app.core.config import Settings, get_settings
from app.core.types import CurrentUser
from app.db.session import session_scope
from app.services.container import ServiceContainer


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """One transaction per request: commit on success, roll back on error."""
    async with session_scope(request.app.state.session_factory) as session:
        yield session


def get_clock() -> Clock:
    return Clock()


def get_current_user(settings: Annotated[Settings, Depends(get_settings)]) -> CurrentUser:
    """MVP single-user mode: always the configured user.

    Later this verifies the Supabase JWT (core/security.JWTVerifier). Nothing
    else in the app changes when that happens.
    """
    return CurrentUser(id=settings.dev_user_id, email=settings.dev_user_email)


def get_services(
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> ServiceContainer:
    return ServiceContainer(session, settings, clock)


SessionDep = Annotated[AsyncSession, Depends(get_session)]
UserDep = Annotated[CurrentUser, Depends(get_current_user)]
ServicesDep = Annotated[ServiceContainer, Depends(get_services)]
