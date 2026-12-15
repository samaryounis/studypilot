"""Builds repositories and services for one request, lazily. Routers, jobs and
(later) the agent all ask the container instead of wiring objects by hand."""

from functools import cached_property

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import Clock
from app.core.config import Settings
from app.repositories.account_repo import AccountRepository
from app.services.profile_service import ProfileService


class ServiceContainer:
    def __init__(self, session: AsyncSession, settings: Settings, clock: Clock):
        self.session = session
        self.settings = settings
        self.clock = clock

    # Repositories
    @cached_property
    def accounts(self) -> AccountRepository:
        return AccountRepository(self.session)

    # Services (L2)
    @cached_property
    def profile(self) -> ProfileService:
        return ProfileService(self.accounts)
