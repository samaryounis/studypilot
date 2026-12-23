"""Sends due reminders to the bell, once a minute, for as long as the server
runs. A failed round is logged and the next one tries again; nothing is lost,
because a reminder only counts as sent once its notification is saved.
Each round also grades mock exams whose time ran out, and once an hour the
loop deletes imported group chats older than 30 days."""

import asyncio
import logging

from fastapi import FastAPI

from app.core.clock import Clock
from app.db.session import session_scope
from app.jobs.exam_expiry import close_overdue_exams
from app.services.container import ServiceContainer

logger = logging.getLogger(__name__)


async def send_due_reminders(app: FastAPI, clock: Clock | None = None) -> int:
    state = app.state
    async with session_scope(state.session_factory) as session:
        services = ServiceContainer(
            session, state.settings, clock or Clock(), state.embedder, state.storage, state.llm
        )
        return await services.reminders.deliver_due()


async def purge_old_chats(app: FastAPI, clock: Clock | None = None) -> int:
    state = app.state
    async with session_scope(state.session_factory) as session:
        services = ServiceContainer(
            session, state.settings, clock or Clock(), state.embedder, state.storage, state.llm
        )
        return await services.summaries.purge_expired()


async def reminder_loop(app: FastAPI) -> None:
    every = app.state.settings.reminder_check_seconds
    rounds_per_purge = max(1, 3600 // every)
    rounds = 0
    while True:
        if rounds % rounds_per_purge == 0:
            try:
                purged = await purge_old_chats(app)
                if purged:
                    logger.info("Deleted %d group chats older than 30 days", purged)
            except Exception:
                logger.exception("Could not delete old group chats")
        rounds += 1
        try:
            sent = await send_due_reminders(app)
            if sent:
                logger.info("Sent %d reminders", sent)
        except Exception:
            logger.exception("Could not send reminders")
        try:
            closed = await close_overdue_exams(app)
            if closed:
                logger.info("Submitted %d mock exams whose time was up", closed)
        except Exception:
            logger.exception("Could not submit mock exams whose time was up")
        await asyncio.sleep(every)
