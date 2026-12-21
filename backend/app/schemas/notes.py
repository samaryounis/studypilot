from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

Fraction = Annotated[float, Field(ge=0, le=1)]  # of the slide's width or height
Color = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]


class StrokeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool: Literal["pen", "highlighter"]
    color: Color
    width: Annotated[float, Field(gt=0, le=0.1)]  # a fraction of the slide's width
    points: Annotated[list[tuple[Fraction, Fraction]], Field(min_length=1, max_length=4000)]


class NoteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    x: Fraction
    y: Fraction
    text: Annotated[str, Field(max_length=2000)]
    color: Color


class SlideNotesIn(BaseModel):
    """Everything drawn and written on one slide. Empty lists clear it."""

    model_config = ConfigDict(extra="forbid")

    strokes: Annotated[list[StrokeIn], Field(max_length=500)] = []
    notes: Annotated[list[NoteIn], Field(max_length=100)] = []


class SlideNotesOut(SlideNotesIn):
    model_config = ConfigDict(extra="ignore")

    page: int


class SlideViewOut(BaseModel):
    """Can the real slides be shown? preparing: a PowerPoint file is being
    turned into a PDF (ask again in a few seconds); unavailable: show text."""

    status: Literal["ready", "preparing", "unavailable"]
    page_count: int | None
    file_name: str
    course_id: UUID
