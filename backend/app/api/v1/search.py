from fastapi import APIRouter

from app.api.deps import ServicesDep, UserDep
from app.schemas.search import AskRequest, AskResponse, SearchRequest, SearchResponse

router = APIRouter(tags=["search"])


@router.post("/search", response_model=SearchResponse)
async def search(body: SearchRequest, user: UserDep, services: ServicesDep) -> SearchResponse:
    return await services.search.search(user.id, body)


@router.post("/ask", response_model=AskResponse)
async def ask(body: AskRequest, user: UserDep, services: ServicesDep) -> AskResponse:
    return await services.search.ask(user.id, body)
