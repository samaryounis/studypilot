"""The real slides (as a PDF) and each student's own notes on them."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Request, Response, status

from app.api.deps import ServicesDep, UserDep
from app.ingestion.slide_converter import converter_available
from app.jobs.slide_view import failed_recently, is_running, prepare_views
from app.schemas.notes import SlideNotesIn, SlideNotesOut, SlideViewOut

router = APIRouter(tags=["slides"])


@router.get("/materials/{material_id}/view", response_model=SlideViewOut)
async def get_slide_view(
    material_id: UUID,
    user: UserDep,
    services: ServicesDep,
    request: Request,
    background: BackgroundTasks,
) -> SlideViewOut:
    """ready: GET /file shows the slides. preparing: a PowerPoint file is being
    turned into a PDF (started now if needed). unavailable: show the text."""
    material = await services.materials.viewable(user.id, material_id)

    def answer(state: Literal["ready", "preparing", "unavailable"]) -> SlideViewOut:
        return SlideViewOut(
            status=state,
            page_count=material.page_count,
            file_name=material.file_name,
            course_id=material.course_id,
        )

    if services.materials.view_file_path(material):
        return answer("ready")
    can_convert = request.app.state.settings.make_slide_views and converter_available()
    if material.status != "ready" or not can_convert:
        return answer("unavailable")
    if is_running(material_id):
        return answer("preparing")
    if failed_recently(material_id):
        return answer("unavailable")
    background.add_task(prepare_views, request.app, [material_id])
    return answer("preparing")


@router.get("/materials/{material_id}/file", response_class=Response)
async def get_slide_file(material_id: UUID, user: UserDep, services: ServicesDep) -> Response:
    content = await services.materials.view_file(user.id, material_id)
    return Response(
        content,
        media_type="application/pdf",
        # Private: the browser may keep it for an hour, shared caches may not.
        headers={"Cache-Control": "private, max-age=3600"},
    )


@router.get("/materials/{material_id}/notes", response_model=list[SlideNotesOut])
async def get_notes(material_id: UUID, user: UserDep, services: ServicesDep):
    return await services.materials.get_notes(user.id, material_id)


@router.put("/materials/{material_id}/notes/{page}", status_code=status.HTTP_204_NO_CONTENT)
async def save_notes(
    material_id: UUID, page: int, body: SlideNotesIn, user: UserDep, services: ServicesDep
) -> Response:
    await services.materials.save_notes(user.id, material_id, page, body)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
