from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Request, status

from app.api.deps import ServicesDep, UserDep
from app.jobs.question_prep import prepare_questions
from app.schemas.progress import ReviewQuizCreate
from app.schemas.quiz import (
    AnswerFeedbackOut,
    AnswerSubmit,
    ExtraTimeRequest,
    QuizCreate,
    QuizFinishOut,
    QuizOut,
    QuizTimeOut,
)

router = APIRouter(prefix="/quizzes", tags=["quizzes"])


@router.post("", response_model=QuizOut, status_code=status.HTTP_201_CREATED)
async def create_quiz(
    body: QuizCreate,
    user: UserDep,
    services: ServicesDep,
    request: Request,
    background: BackgroundTasks,
) -> QuizOut:
    await services.usage.ensure_can_quiz(user)
    quiz = await services.quizzes.create_quiz(user.id, body)
    # After the answer is sent: refill what this quiz used, for the next one.
    background.add_task(prepare_questions, request.app, quiz.material_ids, user.id)
    return quiz


@router.post("/review", response_model=QuizOut, status_code=status.HTTP_201_CREATED)
async def create_review_quiz(
    body: ReviewQuizCreate, user: UserDep, services: ServicesDep
) -> QuizOut:
    await services.usage.ensure_can_quiz(user)
    return await services.quizzes.create_review_quiz(user.id, body)


@router.get("/{quiz_id}", response_model=QuizOut)
async def get_quiz(quiz_id: UUID, user: UserDep, services: ServicesDep) -> QuizOut:
    return await services.quizzes.get_quiz(user.id, quiz_id)


@router.post("/{quiz_id}/answers", response_model=AnswerFeedbackOut)
async def submit_answer(
    quiz_id: UUID, body: AnswerSubmit, user: UserDep, services: ServicesDep
) -> AnswerFeedbackOut:
    return await services.quizzes.submit_answer(user.id, quiz_id, body)


@router.post("/{quiz_id}/finish", response_model=QuizFinishOut)
async def finish_quiz(quiz_id: UUID, user: UserDep, services: ServicesDep) -> QuizFinishOut:
    return await services.quizzes.finish_quiz(user.id, quiz_id)


@router.post("/{quiz_id}/time", response_model=QuizTimeOut)
async def add_time(
    quiz_id: UUID, body: ExtraTimeRequest, user: UserDep, services: ServicesDep
) -> QuizTimeOut:
    """Extra time for a timed quiz that is still running."""
    return await services.quizzes.add_time(user.id, quiz_id, body)
