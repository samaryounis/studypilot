from uuid import UUID

from pydantic import BaseModel, ConfigDict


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
    progress: float  # 0-1, whole course
    mastery: float | None


class TopicDoneIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    completed: bool
