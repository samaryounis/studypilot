from fastapi import APIRouter

from app.api.v1 import courses, health, materials, me, search

api_router = APIRouter(prefix="/api/v1")
for module in (health, me, courses, materials, search):
    api_router.include_router(module.router)
