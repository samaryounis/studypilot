from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class MyTopicOut(BaseModel):
    done: bool  # the student marked it as done
    progress: float  # 0-1: share of its slides they were quizzed on (1 when done)
    mastery: float | None  # 0-1: average latest score on its questions
    answered: int


class TopicOut(BaseModel):
    id: UUID
    name: str
    summary: str
    position: int  # 1, 2, 3… across the whole course
    material_id: UUID
    file_name: str
    page_from: int
    page_to: int
    prereqs: list[UUID]  # earlier topics this one builds on
    est_minutes: int
    my: MyTopicOut


class RoadmapOut(BaseModel):
    course_id: UUID
    topics: list[TopicOut]
    building: bool  # some files are still being organized into topics
    can_edit: bool  # the class admin: may rename, reorder, merge, split, rebuild
    progress: float  # 0-1, whole course
    mastery: float | None


class TopicDoneIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    completed: bool


TopicName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class TopicUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: TopicName | None = None
    summary: Annotated[str, StringConstraints(strip_whitespace=True, max_length=400)] | None = None


class TopicMerge(BaseModel):
    """Join this topic with another one right next to it in the same file."""

    model_config = ConfigDict(extra="forbid")

    with_topic_id: UUID


class TopicSplit(BaseModel):
    """Cut a topic in two: slides from at_page on become a new topic."""

    model_config = ConfigDict(extra="forbid")

    at_page: Annotated[int, Field(ge=2)]
    name: TopicName


class RoadmapOrderUpdate(BaseModel):
    """Every topic of the course, in the new order."""

    model_config = ConfigDict(extra="forbid")

    topic_ids: Annotated[list[UUID], Field(min_length=1, max_length=1000)]


class RoadmapGenerate(BaseModel):
    """Write the topics again with the AI (all files when none are given).
    Replaces those files' topics, edits included."""

    model_config = ConfigDict(extra="forbid")

    material_ids: Annotated[list[UUID], Field(min_length=1, max_length=50)] | None = None


class RoadmapGenerateOut(BaseModel):
    files: int  # how many files are being organized again
