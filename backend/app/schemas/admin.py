from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AllowedUserOut(BaseModel):
    email: str
    is_admin: bool  # site admin (from ADMIN_EMAILS): can't be removed here
    has_account: bool  # a sign-in account exists
    added_at: datetime | None
    last_sign_in_at: datetime | None


class AllowedUserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # A plain shape check (Supabase checks the rest); stored lowercase.
    email: Annotated[str, Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]

    @field_validator("email", mode="before")
    @classmethod
    def _normalize(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value


class AccessGrantedOut(BaseModel):
    """temp_password is shown once, to the admin, to pass on. None when the
    person already had an account (their password is unchanged)."""

    user: AllowedUserOut
    temp_password: str | None


class PasswordResetOut(BaseModel):
    temp_password: str


class UsagePersonOut(BaseModel):
    """One person's AI calls in the period. user_id None: work nobody asked
    for (such as catching up after a restart)."""

    user_id: UUID | None
    name: str | None
    email: str | None  # None when no sign-in account matches
    calls: int
    input_tokens: int
    output_tokens: int
    cost_usd: float | None  # None: no price set (AI_PRICES) for the models used
    by_feature: dict[str, int]  # calls per feature, e.g. {"chat": 12, "embed": 30}
    last_used_at: datetime


class UsageModelOut(BaseModel):
    model: str
    calls: int
    input_tokens: int
    output_tokens: int
    cost_usd: float | None


class UsageReportOut(BaseModel):
    days: int  # 1 = today
    since: datetime  # midnight starting the first day, in the admin's time zone
    calls: int
    input_tokens: int
    output_tokens: int
    cost_usd: float | None
    people: list[UsagePersonOut]  # most calls first
    models: list[UsageModelOut]  # most calls first
