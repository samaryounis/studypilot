from fastapi import APIRouter

from app.api.deps import ServicesDep, UserDep
from app.core.errors import Forbidden
from app.schemas.search import AskRequest, AskResponse, SearchRequest, SearchResponse

router = APIRouter(tags=["search"])


@router.post("/search", response_model=SearchResponse)
async def search(body: SearchRequest, user: UserDep, services: ServicesDep) -> SearchResponse:
    return await services.search.search(user.id, body)


@router.post("/ask", response_model=AskResponse)
async def ask(body: AskRequest, user: UserDep, services: ServicesDep) -> AskResponse:
    """One-off questions, before the chat existed. Kept for the site admin
    (testing): its answers aren't saved, so they can't count toward the
    daily limit. Everyone else uses the chat."""
    if not user.is_admin:
        raise Forbidden("Ask in the course chat instead.")
    return await services.search.ask(user.id, body)
