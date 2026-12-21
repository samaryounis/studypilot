from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, File, Form, Request, Response, UploadFile, status

from app.api.deps import ServicesDep, UserDep
from app.jobs.ingestion_runner import run_ingestion
from app.schemas.materials import (
    MaterialKind,
    MaterialOut,
    MaterialStatusOut,
    MaterialUploadedOut,
    PageContentOut,
)

router = APIRouter(tags=["materials"])


@router.post(
    "/courses/{course_id}/materials",
    response_model=MaterialUploadedOut,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_material(
    course_id: UUID,
    request: Request,
    background: BackgroundTasks,
    user: UserDep,
    services: ServicesDep,
    file: Annotated[UploadFile, File()],
    kind: Annotated[MaterialKind, Form()] = "slides",
):
    content = await file.read()
    result = await services.materials.upload(
        user.id, course_id, file.filename or "upload", content, kind
    )
    background.add_task(run_ingestion, request.app, result.material_id)
    return result


@router.get("/courses/{course_id}/materials", response_model=list[MaterialOut])
async def list_materials(
    course_id: UUID, user: UserDep, services: ServicesDep, status: str | None = None
):
    return await services.materials.list(user.id, course_id, status)


@router.get("/materials/{material_id}/status", response_model=MaterialStatusOut)
async def get_material_status(material_id: UUID, user: UserDep, services: ServicesDep):
    return await services.materials.get_status(user.id, material_id)


@router.get("/materials/{material_id}/pages/{page}", response_model=PageContentOut)
async def get_material_page(material_id: UUID, page: int, user: UserDep, services: ServicesDep):
    return await services.materials.get_page(user.id, material_id, page)


@router.post(
    "/materials/{material_id}/retry",
    response_model=MaterialUploadedOut,
    status_code=status.HTTP_202_ACCEPTED,
)
async def retry_material(
    material_id: UUID,
    request: Request,
    background: BackgroundTasks,
    user: UserDep,
    services: ServicesDep,
):
    result = await services.materials.retry(user.id, material_id)
    background.add_task(run_ingestion, request.app, material_id)
    return result


@router.delete("/materials/{material_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_material(material_id: UUID, user: UserDep, services: ServicesDep) -> Response:
    await services.materials.delete(user.id, material_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
