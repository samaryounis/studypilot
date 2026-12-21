from fastapi import APIRouter

from app.api.v1 import admin, auth, chat, courses, health, materials, me, quizzes, search

api_router = APIRouter(prefix="/api/v1")
for module in (health, auth, me, courses, materials, search, quizzes, chat, admin):
    api_router.include_router(module.router)
