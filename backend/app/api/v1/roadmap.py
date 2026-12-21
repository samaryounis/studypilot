from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Request, Response, status

from app.api.deps import ServicesDep, UserDep
from app.jobs.roadmap_builder import build_roadmaps
from app.schemas.roadmap import RoadmapOut, TopicDoneIn

router = APIRouter(tags=["roadmap"])


@router.get("/courses/{course_id}/roadmap", response_model=RoadmapOut)
async def get_roadmap(
    course_id: UUID,
    user: UserDep,
    services: ServicesDep,
    request: Request,
    background: BackgroundTasks,
) -> RoadmapOut:
    roadmap = await services.roadmap.get_roadmap(user.id, course_id)
    if roadmap.building:
        # Files without topics (older ones, or the AI was busy): write them now.
        pending = await services.roadmap.files_to_organize(course_id)
        background.add_task(build_roadmaps, request.app, pending)
    return roadmap


@router.post("/topics/{topic_id}/complete", status_code=status.HTTP_204_NO_CONTENT)
async def complete_topic(
    topic_id: UUID, body: TopicDoneIn, user: UserDep, services: ServicesDep
) -> Response:
    await services.roadmap.mark_done(user.id, topic_id, body.completed)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
