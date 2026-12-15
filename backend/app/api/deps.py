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
    """One transaction per request: commit on success, roll back on error.

    Used with scope="function": the commit happens as soon as the endpoint
    returns, before the response is sent and before background tasks start.
    So a background job always sees the rows the request created, and a
    failed commit is reported to the client instead of being lost."""
    async with session_scope(request.app.state.session_factory) as session:
        yield session


def get_clock() -> Clock:
    return Clock()


def get_services(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session, scope="function")],
    settings: Annotated[Settings, Depends(get_settings)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> ServiceContainer:
    state = request.app.state
    return ServiceContainer(session, settings, clock, state.embedder, state.storage, state.llm)


async def get_current_user(
    settings: Annotated[Settings, Depends(get_settings)],
    services: Annotated[ServiceContainer, Depends(get_services)],
) -> CurrentUser:
    """MVP single-user mode: always the configured user, who may create courses.

    Later this verifies the Supabase JWT (core/security.JWTVerifier). Nothing
    else in the app changes when that happens.
    """
    user = CurrentUser(id=settings.dev_user_id, email=settings.dev_user_email)
    await services.profile.ensure_profile(user, can_create_course=True)
    return user


SessionDep = Annotated[AsyncSession, Depends(get_session, scope="function")]
UserDep = Annotated[CurrentUser, Depends(get_current_user)]
ServicesDep = Annotated[ServiceContainer, Depends(get_services)]
