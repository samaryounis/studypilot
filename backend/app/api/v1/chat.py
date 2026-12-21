from uuid import UUID

from fastapi import APIRouter, Response, status

from app.api.deps import ServicesDep, UserDep
from app.schemas.chat import MessageOut, SendMessageOut, SendMessageRequest, ThreadCreate, ThreadOut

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
    return await services.chat.send_message(user.id, thread_id, body)


@router.delete("/threads/{thread_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_thread(thread_id: UUID, user: UserDep, services: ServicesDep) -> Response:
    await services.chat.delete_thread(user.id, thread_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
