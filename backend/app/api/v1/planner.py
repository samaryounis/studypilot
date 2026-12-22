"""Events, tasks and reminders (spec §6.10)."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Response, status

from app.api.deps import ServicesDep, UserDep
from app.schemas.planner import (
    DoneIn,
    EventIn,
    EventOut,
    EventUpdate,
    ReminderIn,
    ReminderOut,
    TaskIn,
    TaskOut,
    TasksDoneIn,
    TasksDoneOut,
    TaskUpdate,
)

router = APIRouter(tags=["planner"])
NO_CONTENT = status.HTTP_204_NO_CONTENT


@router.get("/events", response_model=list[EventOut])
async def list_events(
    user: UserDep,
    services: ServicesDep,
    start: Annotated[datetime | None, Query(alias="from")] = None,
    end: Annotated[datetime | None, Query(alias="to")] = None,
    course_id: UUID | None = None,
    include_done: bool = False,
):
    """The student's events by date, between from and to if given."""
    return await services.events.list(
        user, start=start, end=end, course_id=course_id, include_done=include_done
    )


@router.post("/events", response_model=EventOut, status_code=status.HTTP_201_CREATED)
async def create_event(body: EventIn, user: UserDep, services: ServicesDep):
    return await services.events.create(user, body)


@router.patch("/events/{event_id}", response_model=EventOut)
async def update_event(event_id: UUID, body: EventUpdate, user: UserDep, services: ServicesDep):
    return await services.events.update(user, event_id, body)


@router.post("/events/{event_id}/done", response_model=EventOut)
async def event_done(event_id: UUID, body: DoneIn, user: UserDep, services: ServicesDep):
    return await services.events.set_done(user, event_id, body.done)


@router.delete("/events/{event_id}", status_code=NO_CONTENT)
async def delete_event(event_id: UUID, user: UserDep, services: ServicesDep) -> Response:
    await services.events.delete(user, event_id)
    return Response(status_code=NO_CONTENT)


@router.get("/tasks", response_model=list[TaskOut])
async def list_tasks(
    user: UserDep,
    services: ServicesDep,
    status: Literal["open", "done", "all"] = "open",
    course_id: UUID | None = None,
):
    return await services.tasks.list(user, status=status, course_id=course_id)


@router.post("/tasks", response_model=TaskOut, status_code=201)
async def create_task(body: TaskIn, user: UserDep, services: ServicesDep):
    return await services.tasks.create(user, body)


@router.post("/tasks/done", response_model=TasksDoneOut)
async def tasks_done(body: TasksDoneIn, user: UserDep, services: ServicesDep):
    """Tick (or untick) one task or several at once."""
    return await services.tasks.set_done(user, body.ids, body.done)


@router.patch("/tasks/{task_id}", response_model=TaskOut)
async def update_task(task_id: UUID, body: TaskUpdate, user: UserDep, services: ServicesDep):
    return await services.tasks.update(user, task_id, body)


@router.delete("/tasks/{task_id}", status_code=NO_CONTENT)
async def delete_task(task_id: UUID, user: UserDep, services: ServicesDep) -> Response:
    await services.tasks.delete(user, task_id)
    return Response(status_code=NO_CONTENT)


@router.post("/reminders", response_model=ReminderOut, status_code=201)
async def add_reminder(body: ReminderIn, user: UserDep, services: ServicesDep):
    return await services.reminders.add(user, body)


@router.delete("/reminders/{reminder_id}", status_code=NO_CONTENT)
async def delete_reminder(reminder_id: UUID, user: UserDep, services: ServicesDep) -> Response:
    await services.reminders.delete(user, reminder_id)
    return Response(status_code=NO_CONTENT)
