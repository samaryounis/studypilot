from uuid import UUID

from fastapi import APIRouter, Response, status

from app.api.deps import ServicesDep, UserDep
from app.schemas.courses import (
    CourseCreate,
    CourseCreatedOut,
    CourseDetailOut,
    CourseOut,
    CourseUpdate,
)
from app.schemas.progress import CourseProgressOut

router = APIRouter(prefix="/courses", tags=["courses"])


@router.get("", response_model=list[CourseOut])
async def list_courses(user: UserDep, services: ServicesDep) -> list[CourseOut]:
    return await services.courses.list_my_courses(user.id)


@router.post("", response_model=CourseCreatedOut, status_code=status.HTTP_201_CREATED)
async def create_course(body: CourseCreate, user: UserDep, services: ServicesDep):
    return await services.courses.create(user.id, body)


@router.get("/{course_id}", response_model=CourseDetailOut)
async def get_course(course_id: UUID, user: UserDep, services: ServicesDep):
    return await services.courses.get_detail(user.id, course_id)


@router.patch("/{course_id}", response_model=CourseOut)
async def rename_course(course_id: UUID, body: CourseUpdate, user: UserDep, services: ServicesDep):
    return await services.courses.rename(user.id, course_id, body)


@router.delete("/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_course(course_id: UUID, user: UserDep, services: ServicesDep) -> Response:
    await services.courses.delete(user.id, course_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{course_id}/progress", response_model=CourseProgressOut)
async def get_progress(course_id: UUID, user: UserDep, services: ServicesDep):
    return await services.progress.course_progress(user.id, course_id)
