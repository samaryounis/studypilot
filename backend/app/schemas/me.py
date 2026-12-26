from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID
from zoneinfo import available_timezones

from pydantic import BaseModel, ConfigDict, Field, field_validator


class MeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    display_name: str
    timezone: str
    language: str
    daily_goal_minutes: int
    notification_prefs: dict
    is_admin: bool = False  # site admin: the web app shows the Admin page


class MeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: Annotated[str, Field(min_length=1, max_length=80)] | None = None
    timezone: str | None = None
    language: Literal["en", "ar"] | None = None
    daily_goal_minutes: Annotated[int, Field(ge=0, le=1440)] | None = None
    notification_prefs: dict | None = None

    @field_validator("timezone")
    @classmethod
    def _known_timezone(cls, value: str | None) -> str | None:
        if value is not None and value not in available_timezones():
            raise ValueError("unknown timezone")
        return value


class AccountDeleteIn(BaseModel):
    """Deleting an account can't be undone, so the request must say so."""

    model_config = ConfigDict(extra="forbid")

    confirm: Literal[True]


class DataExportOut(BaseModel):
    """Everything the app keeps about one person, to download as a file."""

    app: Literal["StudyPilot"] = "StudyPilot"
    format_version: int = 1
    exported_at: datetime
    profile: dict[str, Any]
    data: dict[str, list[dict[str, Any]]]
