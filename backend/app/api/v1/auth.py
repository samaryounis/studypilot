from fastapi import APIRouter, status

from app.api.deps import ServicesDep
from app.schemas.access import SignupOut, SignupRequest

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", response_model=SignupOut, status_code=status.HTTP_201_CREATED)
async def signup(body: SignupRequest, services: ServicesDep) -> SignupOut:
    """Makes an account with the invite code from the shared link. No sign-in
    needed (that's the point); the code is the permission."""
    return await services.signup.signup(body)
