from fastapi import APIRouter, Response
from sqlalchemy import text

from app.api.deps import SessionDep
from app.core.config import get_settings
from app.schemas.common import HealthOut

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthOut)
async def health(session: SessionDep, response: Response) -> HealthOut:
    # Checks the database directly: a router-level probe, not a use case.
    try:
        await session.execute(text("SELECT 1"))
        db = "ok"
    except Exception:
        db = "down"
        response.status_code = 503
    return HealthOut(
        status="ok" if db == "ok" else "degraded", db=db, version=get_settings().app_version
    )
