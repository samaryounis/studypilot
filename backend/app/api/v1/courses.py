from uuid import UUID

from fastapi import APIRouter, status

from app.api.deps import ServicesDep, UserDep
from app.schemas.courses import CourseCreate, CourseCreatedOut, CourseDetailOut, CourseOut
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


@router.get("/{course_id}/progress", response_model=CourseProgressOut)
async def get_progress(course_id: UUID, user: UserDep, services: ServicesDep):
    return await services.progress.course_progress(user.id, course_id)
