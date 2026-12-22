"""Group chat imports, their summaries and items, and each student's own
decision on each item."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, func, select

from app.db.models import ChatImport, ChatSummary, ChatSummaryItem, ChatSummaryItemState
from app.repositories.base import BaseRepository


class SummaryRepository(BaseRepository):
    # ---- imports ----

    async def add_import(self, row: ChatImport) -> ChatImport:
        self.session.add(row)
        await self.session.flush()
        return row

    async def get_import(self, import_id: UUID) -> ChatImport | None:
        return await self.session.get(ChatImport, import_id)

    async def latest_import(self, course_id: UUID, now: datetime) -> ChatImport | None:
        return await self._one_or_none(
            select(ChatImport)
            .where(ChatImport.course_id == course_id, ChatImport.expires_at > now)
            .order_by(ChatImport.created_at.desc())
            .limit(1)
        )

    async def delete_imports_by(self, course_id: UUID, user_id: UUID) -> None:
        """A new import replaces the same student's earlier one in the course."""
        await self.session.execute(
            delete(ChatImport).where(
                ChatImport.course_id == course_id, ChatImport.imported_by == user_id
            )
        )

    async def delete_import(self, row: ChatImport) -> None:
        await self.session.delete(row)
        await self.session.flush()

    async def purge_expired(self, now: datetime) -> int:
        result = await self.session.execute(delete(ChatImport).where(ChatImport.expires_at <= now))
        return result.rowcount or 0

    # ---- summaries ----

    async def add_summary(
        self, summary: ChatSummary, items: Sequence[ChatSummaryItem]
    ) -> ChatSummary:
        self.session.add(summary)
        await self.session.flush()
        for item in items:
            item.summary_id = summary.id
            self.session.add(item)
        await self.session.flush()
        return summary

    async def latest_summary(self, course_id: UUID) -> ChatSummary | None:
        return await self._one_or_none(
            select(ChatSummary)
            .where(ChatSummary.course_id == course_id)
            .order_by(ChatSummary.created_at.desc(), ChatSummary.id)
            .limit(1)
        )

    async def made_since(self, user_id: UUID, since: datetime) -> int:
        return (
            await self.session.execute(
                select(func.count())
                .select_from(ChatSummary)
                .where(ChatSummary.created_by == user_id, ChatSummary.created_at >= since)
            )
        ).scalar_one()

    # ---- items and decisions ----

    async def items_with_state(
        self, summary_id: UUID, user_id: UUID
    ) -> list[tuple[ChatSummaryItem, ChatSummaryItemState | None]]:
        rows = await self.session.execute(
            select(ChatSummaryItem, ChatSummaryItemState)
            .outerjoin(
                ChatSummaryItemState,
                (ChatSummaryItemState.item_id == ChatSummaryItem.id)
                & (ChatSummaryItemState.user_id == user_id),
            )
            .where(ChatSummaryItem.summary_id == summary_id)
            .order_by(ChatSummaryItem.position)
        )
        return [(item, state) for item, state in rows.all()]

    async def get_item(self, item_id: UUID) -> tuple[ChatSummaryItem, ChatSummary] | None:
        row = (
            await self.session.execute(
                select(ChatSummaryItem, ChatSummary)
                .join(ChatSummary, ChatSummary.id == ChatSummaryItem.summary_id)
                .where(ChatSummaryItem.id == item_id)
            )
        ).first()
        return (row[0], row[1]) if row else None

    async def get_state(self, user_id: UUID, item_id: UUID) -> ChatSummaryItemState | None:
        return await self.session.get(ChatSummaryItemState, (user_id, item_id))

    async def set_state(
        self,
        user_id: UUID,
        item_id: UUID,
        state: str,
        *,
        event_id: UUID | None = None,
        task_id: UUID | None = None,
    ) -> ChatSummaryItemState:
        row = await self.get_state(user_id, item_id)
        if row is None:
            row = ChatSummaryItemState(user_id=user_id, item_id=item_id, state=state)
            self.session.add(row)
        row.state, row.event_id, row.task_id = state, event_id, task_id
        await self.session.flush()
        return row

    async def clear_state(self, user_id: UUID, item_id: UUID) -> None:
        await self.session.execute(
            delete(ChatSummaryItemState).where(
                ChatSummaryItemState.user_id == user_id, ChatSummaryItemState.item_id == item_id
            )
        )
