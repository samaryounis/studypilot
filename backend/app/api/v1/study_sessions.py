"""Study Partner Mode (spec §6.7): a guided study session through a course."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Request, status

from app.api.deps import ServicesDep, UserDep
from app.domain.path_planner import SECTION_QUIZ
from app.jobs.question_prep import prepare_questions, prepare_section
from app.schemas.study import (
    SectionCompleteOut,
    SessionSummaryOut,
    StudySessionBriefOut,
    StudySessionOut,
    StudyStartRequest,
)

router = APIRouter(prefix="/study-sessions", tags=["study"])


def _prepare_reading(
    background: BackgroundTasks, request: Request, session: StudySessionOut, user_id: UUID
) -> None:
    """After the answer is sent: write the quiz questions for the section she
    is now reading, while she reads it."""
    section = session.current_section
    if section is not None and session.state == "reading":
        background.add_task(
            prepare_section,
            request.app,
            section.material_id,
            section.page_from,
            section.page_to,
            dict(SECTION_QUIZ),
            user_id,
        )


@router.post("", response_model=StudySessionOut, status_code=status.HTTP_201_CREATED)
async def start_session(
    body: StudyStartRequest,
    user: UserDep,
    services: ServicesDep,
    request: Request,
    background: BackgroundTasks,
) -> StudySessionOut:
    session = await services.study_sessions.start(user.id, body)
    _prepare_reading(background, request, session, user.id)
    return session


@router.get("", response_model=list[StudySessionBriefOut])
async def list_sessions(
    user: UserDep, services: ServicesDep, status: Literal["open"] = "open"
) -> list[StudySessionBriefOut]:
    """The sessions to resume (open ones), the most recently used first."""
    return await services.study_sessions.list_open(user.id)


@router.get("/{session_id}", response_model=StudySessionOut)
async def get_session(session_id: UUID, user: UserDep, services: ServicesDep) -> StudySessionOut:
    return await services.study_sessions.get(user.id, session_id)


@router.post("/{session_id}/sections/{section_id}/complete", response_model=SectionCompleteOut)
async def complete_section(
    session_id: UUID,
    section_id: UUID,
    user: UserDep,
    services: ServicesDep,
    request: Request,
    background: BackgroundTasks,
) -> SectionCompleteOut:
    await services.usage.ensure_can_quiz(user)  # a section quiz is a quiz
    out = await services.study_sessions.complete_section(user.id, session_id, section_id)
    if out.quiz is not None:
        # Refill what this quiz used, like any quiz.
        background.add_task(prepare_questions, request.app, out.quiz.material_ids, user.id)
    else:
        _prepare_reading(background, request, out.session, user.id)
    return out


@router.post("/{session_id}/advance", response_model=StudySessionOut)
async def advance_session(
    session_id: UUID,
    user: UserDep,
    services: ServicesDep,
    request: Request,
    background: BackgroundTasks,
) -> StudySessionOut:
    session = await services.study_sessions.advance(user.id, session_id)
    _prepare_reading(background, request, session, user.id)
    return session


@router.post("/{session_id}/end", response_model=SessionSummaryOut)
async def end_session(session_id: UUID, user: UserDep, services: ServicesDep) -> SessionSummaryOut:
    return await services.study_sessions.end(user.id, session_id)
