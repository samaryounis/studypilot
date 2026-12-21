from datetime import datetime
from typing import Annotated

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
