"""Invite codes for signing up. Codes are stored uppercase."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update

from app.db.models import InviteCode
from app.repositories.base import BaseRepository


class InviteRepository(BaseRepository):
    async def live(self) -> InviteCode | None:
        return await self._one_or_none(
            select(InviteCode)
            .where(InviteCode.revoked_at.is_(None))
            .order_by(InviteCode.created_at.desc())
            .limit(1)
        )

    async def is_live(self, code: str) -> bool:
        row = await self._one_or_none(
            select(InviteCode.code).where(
                InviteCode.code == code.strip().upper(), InviteCode.revoked_at.is_(None)
            )
        )
        return row is not None

    async def revoke_all(self, at: datetime) -> None:
        await self.session.execute(
            update(InviteCode).where(InviteCode.revoked_at.is_(None)).values(revoked_at=at)
        )

    async def add(self, code: str, created_by: UUID | None, at: datetime) -> InviteCode:
        invite = InviteCode(code=code.upper(), created_by=created_by, created_at=at)
        self.session.add(invite)
        await self.session.flush()
        return invite
