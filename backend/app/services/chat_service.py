"""ChatService: conversations with the tutor, kept until the student deletes
them (L5 in the plan; this MVP version answers with the RAG answerer, not an
agent). The reply can be streamed: stream_message yields it piece by piece
while it is written, then the saved messages."""

from collections.abc import AsyncIterator
from dataclasses import asdict
from uuid import UUID

from app.ai.rag.answerer import GroundedAnswerer
from app.core.errors import NotFound
from app.core.types import AnswerDraft, ChatTurn, GroundedResult
from app.db.models import ChatMessage, ChatThread
from app.repositories.chat_repo import ChatRepository
from app.schemas.chat import (
    MessageOut,
    SendMessageOut,
    SendMessageRequest,
    StreamReset,
    StreamToken,
    ThreadCreate,
    ThreadOut,
)
from app.services.access_service import AccessService

# How many earlier messages the tutor sees: enough for follow-ups ("explain it
# again", "and an example?"), small enough to keep prompts cheap.
CONTEXT_MESSAGES = 6
TITLE_CHARS = 60


class ChatService:
    def __init__(self, chats: ChatRepository, answerer: GroundedAnswerer, access: AccessService):
        self.chats = chats
        self.answerer = answerer
        self.access = access

    async def list_threads(self, user_id: UUID, course_id: UUID) -> list[ThreadOut]:
        await self.access.get_access(user_id, course_id)
        return [_thread_out(t) for t in await self.chats.list_threads(user_id, course_id)]

    async def create_thread(self, user_id: UUID, req: ThreadCreate) -> ThreadOut:
        await self.access.get_access(user_id, req.course_id)
        return _thread_out(await self.chats.create_thread(user_id=user_id, course_id=req.course_id))

    async def list_messages(self, user_id: UUID, thread_id: UUID) -> list[MessageOut]:
        thread = await self._thread(user_id, thread_id)
        return [_message_out(m) for m in await self.chats.list_messages(thread.id)]

    async def check_thread(self, user_id: UUID, thread_id: UUID) -> None:
        """Raises unless the student may write in this conversation. The stream
        calls it first, so these errors come back as normal HTTP errors."""
        thread = await self._thread(user_id, thread_id)
        await self.access.get_access(user_id, thread.course_id)

    async def send_message(
        self, user_id: UUID, thread_id: UUID, req: SendMessageRequest
    ) -> SendMessageOut:
        """The whole reply at once."""
        async for event in self.stream_message(user_id, thread_id, req):
            if isinstance(event, SendMessageOut):
                return event
        raise AssertionError("stream_message always ends with SendMessageOut")

    async def stream_message(
        self, user_id: UUID, thread_id: UUID, req: SendMessageRequest
    ) -> AsyncIterator[StreamToken | StreamReset | SendMessageOut]:
        """Answers with the recent messages as context: the reply's text while
        it is written, then both messages, saved. If the AI fails, nothing is
        saved (the transaction rolls back), so the student can simply send the
        message again."""
        thread = await self._thread(user_id, thread_id)
        await self.access.get_access(user_id, thread.course_id)  # still a member?
        history = [
            ChatTurn(m.role, m.content)
            for m in await self.chats.recent_for_context(thread.id, CONTEXT_MESSAGES)
        ]
        content = req.content.strip()
        shown = ""
        result: GroundedResult | None = None
        async for item in self.answerer.stream(
            content, [thread.course_id], material_id=req.material_id, history=history
        ):
            if isinstance(item, AnswerDraft):
                if not item.text.startswith(shown):  # the model started again
                    yield StreamReset()
                    shown = ""
                if len(item.text) > len(shown):
                    yield StreamToken(text=item.text[len(shown) :])
                    shown = item.text
            else:
                result = item
        assert result is not None  # answerer.stream always ends with the result

        user_message = await self.chats.add_message(thread.id, role="user", content=content)
        assistant_message = await self.chats.add_message(
            thread.id,
            role="assistant",
            content=result.answer,
            status=result.status,
            citations=[_jsonable(asdict(c)) for c in result.citations],
            missing_info=result.missing_info,
            prompt_version=result.prompt_version,
        )
        await self.chats.touch(thread, title=None if thread.title else _title(content))
        yield SendMessageOut(
            user_message=_message_out(user_message),
            assistant_message=_message_out(assistant_message),
            thread=_thread_out(thread),
        )

    async def delete_thread(self, user_id: UUID, thread_id: UUID) -> None:
        if not await self.chats.delete_thread(thread_id, user_id):
            raise NotFound("Conversation not found")

    async def _thread(self, user_id: UUID, thread_id: UUID) -> ChatThread:
        thread = await self.chats.get_thread(thread_id, user_id)
        if thread is None:
            raise NotFound("Conversation not found")
        return thread


def _title(content: str) -> str:
    flat = " ".join(content.split())
    return flat if len(flat) <= TITLE_CHARS else flat[: TITLE_CHARS - 1].rstrip() + "…"


def _jsonable(data: dict) -> dict:
    return {k: str(v) if isinstance(v, UUID) else v for k, v in data.items()}


def _thread_out(thread: ChatThread) -> ThreadOut:
    return ThreadOut(
        id=thread.id,
        course_id=thread.course_id,
        title=thread.title,
        created_at=thread.created_at,
        updated_at=thread.updated_at,
    )


def _message_out(message: ChatMessage) -> MessageOut:
    return MessageOut(
        id=message.id,
        role=message.role,
        content=message.content,
        status=message.status,
        citations=message.citations,
        missing_info=message.missing_info,
        created_at=message.created_at,
    )
