"""Group chat summaries (spec §6.12): the Group page. A student's imported
chats (say WhatsApp and Telegram) and summaries are their own; nothing here
belongs to a course."""

import io
import zipfile
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Form, Response, UploadFile, status

from app.api.deps import ServicesDep, UserDep
from app.core.errors import ValidationFailed
from app.schemas.summary import AcceptOut, ChatImportOut, GroupOut, SummaryCreate, SummaryOut

router = APIRouter(tags=["group summaries"])
NO_CONTENT = status.HTTP_204_NO_CONTENT
MAX_FILE = 20 * 1024 * 1024  # a WhatsApp export without media is far smaller
MAX_TEXT = 20 * 1024 * 1024  # what we read out of a .zip at most
MAX_PASTE = 2_000_000


def _decode(data: bytes) -> str:
    return data.decode("utf-8-sig", errors="replace")


def _from_zip(data: bytes) -> str:
    """The chat inside a WhatsApp .zip ("_chat.txt" or "WhatsApp Chat with
    X.txt"), or a Telegram result.json. Media files are ignored; the size
    read is capped, so a "zip bomb" cannot fill the memory."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ValidationFailed("This .zip file can't be opened.") from exc
    names = [
        n for n in archive.namelist() if n.lower().endswith((".txt", ".json")) and "/." not in n
    ]
    if not names:
        raise ValidationFailed(
            "There's no chat in this .zip file. From Telegram, export it as "
            '"Machine-readable JSON" and upload result.json.'
        )
    names.sort(key=lambda n: (not n.lower().endswith("_chat.txt"), len(n)))
    with archive.open(names[0]) as handle:
        text = handle.read(MAX_TEXT + 1)
    if len(text) > MAX_TEXT:
        raise ValidationFailed("This chat is too large. Export a smaller chat.")
    return _decode(text)


@router.get("/group", response_model=GroupOut)
async def group(user: UserDep, services: ServicesDep) -> GroupOut:
    return await services.summaries.group(user)


@router.post(
    "/chat-imports",
    response_model=ChatImportOut,
    status_code=status.HTTP_201_CREATED,
)
async def import_chat(
    user: UserDep,
    services: ServicesDep,
    file: Annotated[UploadFile | None, File()] = None,
    text: Annotated[str | None, Form(max_length=MAX_PASTE)] = None,
) -> ChatImportOut:
    """An exported chat as a file (.txt or .zip from WhatsApp, .json from
    Telegram), or pasted text. Phone numbers and emails are removed before
    it is stored; it is deleted after 30 days. A newer export of a group the
    student already has replaces it."""
    filename = None
    if file is not None:
        filename = file.filename
        data = await file.read(MAX_FILE + 1)
        if len(data) > MAX_FILE:
            raise ValidationFailed("This file is too large. Export the chat without media.")
        name = (file.filename or "").lower()
        content = _from_zip(data) if name.endswith(".zip") or data[:2] == b"PK" else _decode(data)
    elif text and text.strip():
        content = text
    else:
        raise ValidationFailed("Choose the exported chat file, or paste the messages.")
    return await services.summaries.import_chat(user, content, filename=filename)


@router.delete("/chat-imports/{import_id}", status_code=NO_CONTENT)
async def delete_import(import_id: UUID, user: UserDep, services: ServicesDep) -> Response:
    await services.summaries.delete_import(user, import_id)
    return Response(status_code=NO_CONTENT)


@router.post("/summaries", response_model=SummaryOut)
async def summarize(body: SummaryCreate, user: UserDep, services: ServicesDep) -> SummaryOut:
    return await services.summaries.summarize(user, body.days)


@router.post("/summary-items/{item_id}/accept", response_model=AcceptOut)
async def accept_item(item_id: UUID, user: UserDep, services: ServicesDep) -> AcceptOut:
    return await services.summaries.accept(user, item_id)


@router.post("/summary-items/{item_id}/dismiss", status_code=NO_CONTENT)
async def dismiss_item(item_id: UUID, user: UserDep, services: ServicesDep) -> Response:
    await services.summaries.dismiss(user, item_id)
    return Response(status_code=NO_CONTENT)


@router.post("/summary-items/{item_id}/restore", status_code=NO_CONTENT)
async def restore_item(item_id: UUID, user: UserDep, services: ServicesDep) -> Response:
    await services.summaries.restore(user, item_id)
    return Response(status_code=NO_CONTENT)
