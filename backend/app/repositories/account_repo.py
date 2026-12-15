"""Whole-account data. Phase 0: the profile only. export_all and
delete_personal_data come once personal tables exist."""

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.db.models import Profile
from app.repositories.base import BaseRepository


class AccountRepository(BaseRepository):
    async def get_profile(self, user_id: UUID) -> Profile | None:
        return await self._one_or_none(select(Profile).where(Profile.id == user_id))

    async def upsert_profile(self, user_id: UUID, display_name_default: str) -> Profile:
        # ON CONFLICT DO NOTHING: safe if two first requests race.
        await self.session.execute(
            insert(Profile)
            .values(id=user_id, display_name=display_name_default)
            .on_conflict_do_nothing(index_elements=[Profile.id])
        )
        return self._require(await self.get_profile(user_id), "Profile")

    async def update_profile(self, user_id: UUID, fields: dict[str, Any]) -> Profile:
        profile = self._require(await self.get_profile(user_id), "Profile")
        for name, value in fields.items():
            setattr(profile, name, value)
        await self.session.flush()
        await self.session.refresh(profile)
        return profile
