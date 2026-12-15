"""What the model must return (kept apart from API schemas, which describe
what the browser sees)."""

from typing import Literal

from pydantic import BaseModel, Field


class GroundedAnswerLLM(BaseModel):
    status: Literal["answered", "partial", "not_found"]
    answer: str = ""
    used_sources: list[str] = Field(default_factory=list)
    missing_info: str | None = None
