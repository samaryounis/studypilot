from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CourseCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, Field(min_length=1, max_length=120)]
    code: Annotated[str, Field(max_length=40)] | None = None
    term: Annotated[str, Field(max_length=40)] | None = None
    color: Annotated[str, Field(max_length=20)] | None = None


class CourseUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, Field(min_length=1, max_length=120)]


class CourseOut(BaseModel):
    id: UUID
    name: str
    code: str | None
    term: str | None
    color: str | None
    role: str
    created_at: datetime


class CourseDetailOut(CourseOut):
    material_count: int


class CourseCreatedOut(CourseOut):
    invite_code: str
