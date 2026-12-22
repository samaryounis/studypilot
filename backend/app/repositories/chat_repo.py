"""Chat threads and messages. Personal data: every read is scoped to the
student who owns the thread."""

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import delete, func, select, update

from app.db.models import ChatMessage, ChatThread
from app.repositories.base import BaseRepository


class ChatRepository(BaseRepository):
    async def create_thread(
        self, *, user_id: UUID, course_id: UUID, title: str | None = None
    ) -> ChatThread:
        thread = ChatThread(user_id=user_id, course_id=course_id, title=title)
        self.session.add(thread)
        await self.session.flush()
        await self.session.refresh(thread)
        return thread

    async def list_threads(self, user_id: UUID, course_id: UUID) -> list[ChatThread]:
        """Most recently used first."""
        rows = await self.session.execute(
            select(ChatThread)
            .where(ChatThread.user_id == user_id, ChatThread.course_id == course_id)
            .order_by(ChatThread.updated_at.desc(), ChatThread.created_at.desc())
        )
        return list(rows.scalars())

    async def get_thread(self, thread_id: UUID, user_id: UUID) -> ChatThread | None:
        return await self._one_or_none(
            select(ChatThread).where(ChatThread.id == thread_id, ChatThread.user_id == user_id)
        )

    async def add_message(
        self,
        thread_id: UUID,
        *,
        role: str,
        content: str,
        status: str | None = None,
        citations: list[dict] | None = None,
        missing_info: str | None = None,
        prompt_version: str | None = None,
        actions: list[dict] | None = None,
    ) -> ChatMessage:
        message = ChatMessage(
            thread_id=thread_id,
            role=role,
            content=content,
            status=status,
            citations=citations or [],
            missing_info=missing_info,
            prompt_version=prompt_version,
            actions=actions or [],
        )
        self.session.add(message)
        await self.session.flush()
        await self.session.refresh(message)
        return message

    async def list_messages(self, thread_id: UUID) -> list[ChatMessage]:
        """Oldest first. Callers check ownership with get_thread first."""
        rows = await self.session.execute(
            select(ChatMessage)
            .where(ChatMessage.thread_id == thread_id)
            .order_by(ChatMessage.created_at, ChatMessage.role.desc())
        )
        return list(rows.scalars())

    async def recent_for_context(self, thread_id: UUID, n: int) -> list[ChatMessage]:
        """The last n messages, oldest first: what the tutor remembers."""
        rows = await self.session.execute(
            select(ChatMessage)
            .where(ChatMessage.thread_id == thread_id)
            .order_by(ChatMessage.created_at.desc(), ChatMessage.role)
            .limit(n)
        )
        return list(reversed(list(rows.scalars())))

    async def touch(self, thread: ChatThread, *, title: str | None = None) -> None:
        """Marks the thread as just used (and names it after its first message)."""
        values: dict = {"updated_at": func.now()}
        if title is not None:
            values["title"] = title
        await self.session.execute(
            update(ChatThread).where(ChatThread.id == thread.id).values(**values)
        )
        await self.session.refresh(thread)

    async def delete_thread(self, thread_id: UUID, user_id: UUID) -> bool:
        result = await self.session.execute(
            delete(ChatThread).where(ChatThread.id == thread_id, ChatThread.user_id == user_id)
        )
        return result.rowcount > 0

    async def active_days(self, user_id: UUID, tz: str, since: datetime) -> list[date]:
        """The student's local dates with at least one question to the tutor."""
        day = func.date(func.timezone(tz, ChatMessage.created_at))
        rows = await self.session.execute(
            select(day)
            .join(ChatThread, ChatThread.id == ChatMessage.thread_id)
            .where(
                ChatThread.user_id == user_id,
                ChatMessage.role == "user",
                ChatMessage.created_at >= since,
            )
            .distinct()
        )
        return list(rows.scalars())

    async def questions_since(self, user_id: UUID, since: datetime) -> int:
        """How many questions the student asked the tutor since a moment."""
        return await self.session.scalar(
            select(func.count())
            .select_from(ChatMessage)
            .join(ChatThread, ChatThread.id == ChatMessage.thread_id)
            .where(
                ChatThread.user_id == user_id,
                ChatMessage.role == "user",
                ChatMessage.created_at >= since,
            )
        )
