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
    past_papers,
    planner,
    plans,
    quizzes,
    review,
    roadmap,
    search,
    slides,
    stats,
    study_sessions,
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
    past_papers,
    review,
    roadmap,
    study_sessions,
    slides,
    plans,
    stats,
    planner,
    notifications,
    summaries,
    chat,
    admin,
):
    api_router.include_router(module.router)
