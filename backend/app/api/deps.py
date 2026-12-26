"""Small functions FastAPI runs before each endpoint (dependencies)."""

import asyncio
from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.asker import note_asker
from app.core.clock import Clock
from app.core.config import Settings, get_settings
from app.core.errors import Forbidden, Unauthorized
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
    return services_for(request, session, settings, clock)


def services_for(
    request: Request, session: AsyncSession, settings: Settings, clock: Clock
) -> ServiceContainer:
    """The services on a given session (a stream opens its own, see chat.py)."""
    state = request.app.state
    return ServiceContainer(
        session,
        settings,
        clock,
        state.embedder,
        state.storage,
        state.llm,
        auth_admin=state.auth_admin,
    )


async def get_current_user(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    services: Annotated[ServiceContainer, Depends(get_services)],
) -> CurrentUser:
    """Who is calling. With AUTH_MODE=supabase: the verified token's user, if
    they are a site admin (ADMIN_EMAILS) or an admin gave them access (Admin
    page). With AUTH_MODE=dev: always DEV_USER, who is a site admin.

    Allowed users may create courses (the MVP is for a few trusted people)."""
    if settings.auth_mode == "dev":
        user = CurrentUser(id=settings.dev_user_id, email=settings.dev_user_email, is_admin=True)
    else:
        claims = await asyncio.to_thread(request.app.state.jwt_verifier.verify, _bearer(request))
        is_admin = claims.email.lower() in settings.admin_email_set
        if not is_admin and not await services.allowed_users.is_allowed(claims.email):
            raise Forbidden("This account isn't allowed to use StudyPilot.")
        user = CurrentUser(id=UUID(claims.sub), email=claims.email, is_admin=is_admin)
    await services.profile.ensure_profile(user, can_create_course=True)
    note_asker(user.id)  # the AI calls of this request are logged as hers
    return user


def _bearer(request: Request) -> str:
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise Unauthorized("Please sign in.")
    return token.strip()


SessionDep = Annotated[AsyncSession, Depends(get_session, scope="function")]
UserDep = Annotated[CurrentUser, Depends(get_current_user)]
ServicesDep = Annotated[ServiceContainer, Depends(get_services)]
