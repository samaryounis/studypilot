from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SignupRequest(BaseModel):
    """Making an account with the invite code from the shared link."""

    model_config = ConfigDict(extra="forbid")

    email: Annotated[str, Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
    password: Annotated[str, Field(min_length=8, max_length=72)]
    invite_code: Annotated[str, Field(min_length=1, max_length=32)]

    @field_validator("email", mode="before")
    @classmethod
    def _normalize(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value


class SignupOut(BaseModel):
    email: str


class InviteOut(BaseModel):
    """The live invite code, or None when sign-up is off."""

    code: str | None
    created_at: datetime | None


class UsageOut(BaseModel):
    """Today's use against the daily limits. A limit of None means no limit
    (site admins)."""

    questions_used: int
    questions_limit: int | None
    quizzes_used: int
    quizzes_limit: int | None
