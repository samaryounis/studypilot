"""The access list behind the Admin page. Emails are stored lowercase."""

from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from app.db.models import AllowedUser
from app.repositories.base import BaseRepository


class AllowedUserRepository(BaseRepository):
    async def is_allowed(self, email: str) -> bool:
        row = await self._one_or_none(
            select(AllowedUser.email).where(AllowedUser.email == email.lower())
        )
        return row is not None

    async def list(self) -> list[AllowedUser]:
        rows = await self.session.execute(select(AllowedUser).order_by(AllowedUser.created_at))
        return list(rows.scalars())

    async def add(self, email: str, added_by: UUID | None) -> bool:
        """True if added, False if the email was already on the list."""
        result = await self.session.execute(
            insert(AllowedUser)
            .values(email=email.lower(), added_by=added_by)
            .on_conflict_do_nothing(index_elements=[AllowedUser.email])
        )
        return result.rowcount > 0

    async def remove(self, email: str) -> bool:
        result = await self.session.execute(
            delete(AllowedUser).where(AllowedUser.email == email.lower())
        )
        return result.rowcount > 0
