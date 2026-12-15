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

    async def upsert_profile(
        self, user_id: UUID, display_name_default: str, can_create_course: bool = False
    ) -> Profile:
        # Safe if two first requests race. On an existing row only the
        # course-creation flag may change, and only from false to true.
        stmt = insert(Profile).values(
            id=user_id,
            display_name=display_name_default,
            can_create_course=can_create_course,
        )
        await self.session.execute(
            stmt.on_conflict_do_update(
                index_elements=[Profile.id],
                set_={
                    "can_create_course": Profile.can_create_course | stmt.excluded.can_create_course
                },
            )
        )
        return self._require(await self.get_profile(user_id), "Profile")

    async def update_profile(self, user_id: UUID, fields: dict[str, Any]) -> Profile:
        profile = self._require(await self.get_profile(user_id), "Profile")
        for name, value in fields.items():
            setattr(profile, name, value)
        await self.session.flush()
        await self.session.refresh(profile)
        return profile
