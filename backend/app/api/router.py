from fastapi import APIRouter

from app.api.v1 import (
    admin,
    auth,
    chat,
    courses,
    exams,
    health,
    materials,
    me,
    notifications,
    planner,
    quizzes,
    review,
    roadmap,
    search,
    slides,
    summaries,
)

api_router = APIRouter(prefix="/api/v1")
for module in (
    health,
    auth,
    me,
    courses,
    materials,
    search,
    quizzes,
    exams,
    review,
    roadmap,
    slides,
    planner,
    notifications,
    summaries,
    chat,
    admin,
):
    api_router.include_router(module.router)
