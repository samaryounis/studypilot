"""Mock exams (spec §6.10). GET /exams/{id} also carries the results once
the exam is graded, so the page needs one call either way."""

from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Request, status

from app.api.deps import ServicesDep, UserDep
from app.jobs.question_prep import prepare_questions
from app.schemas.exam import ExamAnswerSave, ExamCreate, ExamHistoryItem, ExamOut

router = APIRouter(prefix="/exams", tags=["exams"])


@router.post("", response_model=ExamOut, status_code=status.HTTP_201_CREATED)
async def create_exam(
    body: ExamCreate,
    user: UserDep,
    services: ServicesDep,
    request: Request,
    background: BackgroundTasks,
) -> ExamOut:
    await services.usage.ensure_can_quiz(user)
    exam = await services.exams.create(user.id, body)
    # After the answer is sent: refill what this exam used, for the next one.
    materials = await services.exams.material_ids(user.id, exam.id)
    background.add_task(prepare_questions, request.app, materials, user.id)
    return exam


@router.get("", response_model=list[ExamHistoryItem])
async def list_exams(
    user: UserDep, services: ServicesDep, course_id: UUID | None = None
) -> list[ExamHistoryItem]:
    return await services.exams.history(user.id, course_id)


@router.get("/{exam_id}", response_model=ExamOut)
async def get_exam(exam_id: UUID, user: UserDep, services: ServicesDep) -> ExamOut:
    return await services.exams.get(user.id, exam_id)


@router.put("/{exam_id}/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def save_answer(
    exam_id: UUID, item_id: UUID, body: ExamAnswerSave, user: UserDep, services: ServicesDep
) -> None:
    """Autosave: 409 once the exam is submitted or its time is up."""
    await services.exams.save_answer(user.id, exam_id, item_id, body)


@router.post("/{exam_id}/submit", response_model=ExamOut)
async def submit_exam(exam_id: UUID, user: UserDep, services: ServicesDep) -> ExamOut:
    return await services.exams.submit(user.id, exam_id)
