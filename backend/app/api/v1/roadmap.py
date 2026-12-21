from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Request, Response, status

from app.api.deps import ServicesDep, UserDep
from app.jobs.roadmap_builder import any_building, build_roadmaps, queue
from app.schemas.roadmap import (
    RoadmapGenerate,
    RoadmapGenerateOut,
    RoadmapOrderUpdate,
    RoadmapOut,
    TopicDoneIn,
    TopicMerge,
    TopicSplit,
    TopicUpdate,
)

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
    if any_building({t.material_id for t in roadmap.topics}):
        roadmap.building = True  # a rebuild the admin asked for is running
    elif roadmap.building:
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


@router.patch("/topics/{topic_id}", status_code=status.HTTP_204_NO_CONTENT)
async def update_topic(
    topic_id: UUID, body: TopicUpdate, user: UserDep, services: ServicesDep
) -> Response:
    await services.roadmap.update_topic(user.id, topic_id, body)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/topics/{topic_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_topic(topic_id: UUID, user: UserDep, services: ServicesDep) -> Response:
    await services.roadmap.delete_topic(user.id, topic_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/topics/{topic_id}/merge", status_code=status.HTTP_204_NO_CONTENT)
async def merge_topics(
    topic_id: UUID, body: TopicMerge, user: UserDep, services: ServicesDep
) -> Response:
    await services.roadmap.merge(user.id, topic_id, body)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/topics/{topic_id}/split", status_code=status.HTTP_204_NO_CONTENT)
async def split_topic(
    topic_id: UUID, body: TopicSplit, user: UserDep, services: ServicesDep
) -> Response:
    await services.roadmap.split(user.id, topic_id, body)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/courses/{course_id}/roadmap/order", status_code=status.HTTP_204_NO_CONTENT)
async def reorder_roadmap(
    course_id: UUID, body: RoadmapOrderUpdate, user: UserDep, services: ServicesDep
) -> Response:
    await services.roadmap.reorder(user.id, course_id, body)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/courses/{course_id}/roadmap/generate",
    response_model=RoadmapGenerateOut,
    status_code=status.HTTP_202_ACCEPTED,
)
async def generate_roadmap(
    course_id: UUID,
    body: RoadmapGenerate,
    user: UserDep,
    services: ServicesDep,
    request: Request,
    background: BackgroundTasks,
) -> RoadmapGenerateOut:
    """Admin: the AI writes these files' topics again (edits are replaced)."""
    files = await services.roadmap.files_to_rebuild(user.id, course_id, body.material_ids)
    queue(files)
    background.add_task(build_roadmaps, request.app, files, True)
    return RoadmapGenerateOut(files=len(files))
