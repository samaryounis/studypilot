"""Past papers (F14b): upload an old exam, and take exams like it. The AI's
work (reading, writing questions) runs after the response is sent."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, File, Request, UploadFile, status

from app.api.deps import ServicesDep, UserDep
from app.core.errors import ValidationFailed
from app.ingestion.paper_files import MAX_FILE_BYTES, MAX_FILES, TOO_MANY_FILES
from app.jobs.past_papers import run_paper
from app.schemas.exam import ExamOut
from app.schemas.past_paper import PaperExamCreate, PastPaperOut

router = APIRouter(tags=["past papers"])

READ_CHUNK = 1024 * 1024


@router.post(
    "/courses/{course_id}/past-papers",
    response_model=PastPaperOut,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_past_paper(
    course_id: UUID,
    request: Request,
    background: BackgroundTasks,
    user: UserDep,
    services: ServicesDep,
    files: Annotated[list[UploadFile], File(description="A PDF, or photos of the pages in order")],
) -> PastPaperOut:
    if len(files) > MAX_FILES:
        raise ValidationFailed(TOO_MANY_FILES)
    contents = [(f.filename or "exam", await _read_capped(f)) for f in files]
    paper = await services.past_papers.upload(user, course_id, contents)
    background.add_task(run_paper, request.app, paper.id)
    return paper


@router.get("/courses/{course_id}/past-papers", response_model=list[PastPaperOut])
async def list_past_papers(
    course_id: UUID, user: UserDep, services: ServicesDep
) -> list[PastPaperOut]:
    return await services.past_papers.list_for_course(user.id, course_id)


@router.get("/past-papers/{paper_id}", response_model=PastPaperOut)
async def get_past_paper(paper_id: UUID, user: UserDep, services: ServicesDep) -> PastPaperOut:
    return await services.past_papers.get(user.id, paper_id)


@router.post(
    "/past-papers/{paper_id}/retry",
    response_model=PastPaperOut,
    status_code=status.HTTP_202_ACCEPTED,
)
async def retry_past_paper(
    paper_id: UUID,
    request: Request,
    background: BackgroundTasks,
    user: UserDep,
    services: ServicesDep,
) -> PastPaperOut:
    """Read it again if reading failed; otherwise look for the missing
    questions' ideas in the course's files again."""
    paper = await services.past_papers.retry(user.id, paper_id)
    background.add_task(run_paper, request.app, paper.id)
    return paper


@router.delete("/past-papers/{paper_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_past_paper(paper_id: UUID, user: UserDep, services: ServicesDep) -> None:
    await services.past_papers.delete(user.id, paper_id)


@router.post(
    "/past-papers/{paper_id}/exams", response_model=ExamOut, status_code=status.HTTP_201_CREATED
)
async def start_paper_exam(
    paper_id: UUID,
    body: PaperExamCreate,
    request: Request,
    background: BackgroundTasks,
    user: UserDep,
    services: ServicesDep,
) -> ExamOut:
    await services.usage.ensure_can_quiz(user)
    exam = await services.exams.create_from_paper(user.id, paper_id, body.duration_minutes)
    # After the answer is sent: new questions for the ones this exam used.
    background.add_task(run_paper, request.app, paper_id, top_up=True)
    return exam


async def _read_capped(upload: UploadFile) -> bytes:
    """The file's bytes, refusing it once it passes the size limit (without
    reading the rest into memory)."""
    parts, size = [], 0
    while chunk := await upload.read(READ_CHUNK):
        size += len(chunk)
        if size > MAX_FILE_BYTES:
            raise ValidationFailed(
                f"Each file can be up to {MAX_FILE_BYTES // (1024 * 1024)} MB.",
                details={"max_bytes": MAX_FILE_BYTES},
            )
        parts.append(chunk)
    return b"".join(parts)
