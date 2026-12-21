import logging
from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.responses import StreamingResponse

from app.api.deps import ServicesDep, UserDep, get_clock, services_for
from app.api.sse import HEADERS, sse_event
from app.core.clock import Clock
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.db.session import session_scope
from app.schemas.chat import (
    MessageOut,
    SendMessageOut,
    SendMessageRequest,
    StreamToken,
    ThreadCreate,
    ThreadOut,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["chat"])


@router.get("/threads", response_model=list[ThreadOut])
async def list_threads(course_id: UUID, user: UserDep, services: ServicesDep) -> list[ThreadOut]:
    return await services.chat.list_threads(user.id, course_id)


@router.post("/threads", response_model=ThreadOut, status_code=status.HTTP_201_CREATED)
async def create_thread(body: ThreadCreate, user: UserDep, services: ServicesDep) -> ThreadOut:
    return await services.chat.create_thread(user.id, body)


@router.get("/threads/{thread_id}/messages", response_model=list[MessageOut])
async def list_messages(thread_id: UUID, user: UserDep, services: ServicesDep) -> list[MessageOut]:
    return await services.chat.list_messages(user.id, thread_id)


@router.post("/threads/{thread_id}/messages", response_model=SendMessageOut)
async def send_message(
    thread_id: UUID, body: SendMessageRequest, user: UserDep, services: ServicesDep
) -> SendMessageOut:
    await services.usage.ensure_can_ask(user)
    return await services.chat.send_message(user.id, thread_id, body)


@router.post(
    "/threads/{thread_id}/messages/stream",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}}},
)
async def stream_message(
    thread_id: UUID,
    body: SendMessageRequest,
    request: Request,
    user: UserDep,
    services: ServicesDep,
    settings: Annotated[Settings, Depends(get_settings)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> StreamingResponse:
    """The reply as Server-Sent Events while it is written: "token" {text}
    pieces, "reset" {} when the model starts again, then "done" with the saved
    messages (same body as the endpoint above) or "error" {code, message}.

    The request's own transaction ends when this function returns, before the
    stream runs, so the stream opens its own and commits it before "done"."""
    await services.chat.check_thread(user.id, thread_id)  # 404/403 as plain HTTP errors
    await services.usage.ensure_can_ask(user)  # and the daily limit (429)

    async def events() -> AsyncIterator[str]:
        try:
            done: SendMessageOut | None = None
            async with session_scope(request.app.state.session_factory) as session:
                chat = services_for(request, session, settings, clock).chat
                async for event in chat.stream_message(user.id, thread_id, body):
                    if isinstance(event, SendMessageOut):
                        done = event
                    else:
                        name = "token" if isinstance(event, StreamToken) else "reset"
                        yield sse_event(name, event)
            if done is not None:  # saved: the transaction above has committed
                yield sse_event("done", done)
        except AppError as exc:
            yield sse_event("error", {"code": exc.code, "message": exc.message})
        except Exception:
            logger.exception("Chat stream failed")
            yield sse_event("error", {"code": "internal_error", "message": "Something went wrong."})

    return StreamingResponse(events(), media_type="text/event-stream", headers=HEADERS)


@router.delete("/threads/{thread_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_thread(thread_id: UUID, user: UserDep, services: ServicesDep) -> Response:
    await services.chat.delete_thread(user.id, thread_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
