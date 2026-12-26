"""ChatService: conversations with the tutor, kept until the student deletes
them (L5 in the plan; this MVP version answers with the RAG answerer, not an
agent). Study requests ("where do I start?", "I finished") go to the
StudyAssistant, which runs Study Partner Mode; "show me the slides about
X" goes to the SlidesAssistant, which links those slides; planner messages
("what's due?", "remind me to...") go to the PlannerAssistant, which adds
tasks and events and says what it added. The reply can be streamed:
stream_message yields it piece by piece while it is written, then the saved
messages."""

from collections.abc import AsyncIterator
from dataclasses import asdict
from typing import Any
from uuid import UUID

from app.ai.rag.answerer import GroundedAnswerer
from app.core.errors import NotFound
from app.core.types import AnswerDraft, ChatTurn, CurrentUser, GroundedResult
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
from app.services.planner_assistant import PlannerAssistant, PlannerReply
from app.services.slides_assistant import SlidesAssistant
from app.services.study_assistant import StudyAssistant

# How many earlier messages the tutor sees: enough for follow-ups ("explain it
# again", "and an example?"), small enough to keep prompts cheap.
CONTEXT_MESSAGES = 6
TITLE_CHARS = 60


class ChatService:
    def __init__(
        self,
        chats: ChatRepository,
        answerer: GroundedAnswerer,
        access: AccessService,
        planner: PlannerAssistant,
        study: StudyAssistant,
        slides: SlidesAssistant,
    ):
        self.chats = chats
        self.answerer = answerer
        self.access = access
        self.planner = planner
        self.study = study
        self.slides = slides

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
        self, user: CurrentUser, thread_id: UUID, req: SendMessageRequest
    ) -> SendMessageOut:
        """The whole reply at once."""
        async for event in self.stream_message(user, thread_id, req):
            if isinstance(event, SendMessageOut):
                return event
        raise AssertionError("stream_message always ends with SendMessageOut")

    async def stream_message(
        self, user: CurrentUser, thread_id: UUID, req: SendMessageRequest
    ) -> AsyncIterator[StreamToken | StreamReset | SendMessageOut]:
        """Answers with the recent messages as context: the reply's text while
        it is written, then both messages, saved. If the AI fails, nothing is
        saved (the transaction rolls back), so the student can simply send the
        message again."""
        user_id = user.id
        thread = await self._thread(user_id, thread_id)
        await self.access.get_access(user_id, thread.course_id)  # still a member?
        history = [
            ChatTurn(m.role, m.content)
            for m in await self.chats.recent_for_context(thread.id, CONTEXT_MESSAGES)
        ]
        content = req.content.strip()

        studied = await self.study.reply(user, thread.course_id, content)
        if studied is not None:
            async for event in self._reply(thread, content, studied, status="study"):
                yield event
            return
        listed = await self.slides.reply(user_id, thread.course_id, content, req.material_id)
        if listed is not None:
            yield StreamToken(text=listed.text)
            async for event in self._save(
                thread,
                content,
                answer=listed.text,
                status="slides",
                citations=[_jsonable(asdict(c)) for c in listed.citations],
            ):
                yield event
            return
        planned = await self.planner.reply(user_id, thread.course_id, content)
        if planned is not None:
            async for event in self._reply(thread, content, planned, status="planner"):
                yield event
            return

        # Course answers wait while this course's mock exam runs (not saved,
        # so the question can simply be sent again afterwards).
        await self.access.ensure_not_in_exam(user_id, thread.course_id)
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
        async for event in self._save(
            thread,
            content,
            answer=result.answer,
            status=result.status,
            citations=[_jsonable(asdict(c)) for c in result.citations],
            missing_info=result.missing_info,
            prompt_version=result.prompt_version,
        ):
            yield event

    async def _reply(
        self, thread: ChatThread, content: str, reply: PlannerReply, *, status: str
    ) -> AsyncIterator[StreamToken | SendMessageOut]:
        """A reply written by code (planner or study), shown at once and saved."""
        yield StreamToken(text=reply.text)
        async for event in self._save(
            thread,
            content,
            answer=reply.text,
            status=status,
            prompt_version=reply.prompt_version,
            actions=[a.model_dump(mode="json") for a in reply.actions],
        ):
            yield event

    async def _save(
        self, thread: ChatThread, content: str, *, answer: str, **fields: Any
    ) -> AsyncIterator[SendMessageOut]:
        user_message = await self.chats.add_message(thread.id, role="user", content=content)
        assistant_message = await self.chats.add_message(
            thread.id, role="assistant", content=answer, **fields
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
        actions=message.actions or [],
        created_at=message.created_at,
    )
