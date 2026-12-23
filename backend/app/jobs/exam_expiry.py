"""Grades mock exams whose time ran out while nobody had them open. The
minute loop calls it, so the results are ready (and the course's tutor is
back) without waiting for the student to open the exam again."""

from fastapi import FastAPI

from app.core.clock import Clock
from app.db.session import session_scope
from app.services.container import ServiceContainer


async def close_overdue_exams(app: FastAPI, clock: Clock | None = None) -> int:
    state = app.state
    async with session_scope(state.session_factory) as session:
        services = ServiceContainer(
            session, state.settings, clock or Clock(), state.embedder, state.storage, state.llm
        )
        return await services.exams.close_overdue()
