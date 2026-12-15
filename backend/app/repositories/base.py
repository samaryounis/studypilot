from typing import Any

from sqlalchemy import Select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFound


class BaseRepository:
    """Every repository receives the request's session; none opens its own."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def _one_or_none(self, query: Select) -> Any:
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    def _require[T](row: T | None, what: str) -> T:
        if row is None:
            raise NotFound(f"{what} not found")
        return row
