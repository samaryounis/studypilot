"""PastPaperService: a student's old exams from the course's doctor (F14b).

Upload checks the pages and stores them; the AI then reads the paper and
writes the first questions like it, in the background (jobs/past_papers).
The paper is the student's own: nobody else in the course sees it, and the
questions written like it are only used in exams like it.
"""

import asyncio
from datetime import datetime, time
from uuid import UUID
from zoneinfo import ZoneInfo

from app.core.clock import Clock
from app.core.errors import Conflict, NotFound, QuotaExceeded
from app.core.types import CurrentUser
from app.db.models import PastPaper
from app.domain.exam_builder import paper_minutes
from app.ingestion.paper_files import EXTENSIONS, prepare_files
from app.ingestion.storage import StorageClient
from app.ingestion.validators import FileValidator
from app.repositories.account_repo import AccountRepository
from app.repositories.past_paper_repo import PastPaperRepository
from app.schemas.past_paper import PaperSlotOut, PastPaperOut
from app.services.access_service import AccessService

DEFAULT_TZ = "Africa/Cairo"
BUSY = "StudyPilot is still working on this exam. Try again in a moment."


class PastPaperService:
    def __init__(
        self,
        *,
        papers: PastPaperRepository,
        access: AccessService,
        accounts: AccountRepository,
        storage: StorageClient,
        clock: Clock,
        daily_limit: int,
        is_busy=lambda paper_id: False,  # jobs.past_papers.is_busy
    ):
        self.papers = papers
        self.access = access
        self.accounts = accounts
        self.storage = storage
        self.clock = clock
        self.daily_limit = daily_limit
        self.is_busy = is_busy

    async def upload(
        self, user: CurrentUser, course_id: UUID, files: list[tuple[str, bytes]]
    ) -> PastPaperOut:
        """Check and store the pages. The router then has the AI read them."""
        await self.access.get_access(user.id, course_id)
        await self._ensure_can_upload(user)
        # PyMuPDF work (resizing photos) is CPU-bound: off the event loop.
        pages = await asyncio.to_thread(prepare_files, [content for _, content in files])
        paper = await self.papers.create(
            PastPaper(
                user_id=user.id,
                course_id=course_id,
                status="reading",
                files=[],
                file_name=FileValidator.safe_filename(files[0][0] or "exam"),
            )
        )
        stored = []
        for n, page in enumerate(pages, start=1):
            path = f"papers/{paper.id}/{n:02d}.{EXTENSIONS[page.mime]}"
            await self.storage.upload(path, page.content, page.mime)
            stored.append(
                {"path": path, "mime": page.mime, "size": len(page.content), "pages": page.pages}
            )
        paper.files = stored
        await self.papers.flush()
        return (await self._out([paper], user.id))[0]

    async def list_for_course(self, user_id: UUID, course_id: UUID) -> list[PastPaperOut]:
        await self.access.get_access(user_id, course_id)
        return await self._out(await self.papers.list_for_user(user_id, course_id), user_id)

    async def get(self, user_id: UUID, paper_id: UUID) -> PastPaperOut:
        return (await self._out([await self._load(user_id, paper_id)], user_id))[0]

    async def retry(self, user_id: UUID, paper_id: UUID) -> PastPaperOut:
        """Try again: read the paper again if reading failed; otherwise look
        for the missing questions' ideas in the course's files again (after
        the student uploaded more lectures). The router starts the job."""
        paper = await self._load(user_id, paper_id, lock=True)
        if self.is_busy(paper.id) or paper.status in ("reading", "writing"):
            raise Conflict(BUSY)
        paper.status = "writing" if paper.questions else "reading"
        paper.error = None
        await self.papers.flush()
        return (await self._out([paper], user_id))[0]

    async def delete(self, user_id: UUID, paper_id: UUID) -> None:
        """The paper and its pages go; exams taken from it stay as they were."""
        paper = await self._load(user_id, paper_id)
        paths = [f["path"] for f in paper.files]
        await self.papers.delete(paper)
        for path in paths:
            await self.storage.delete(path)

    # ---- helpers ---------------------------------------------------------

    async def _load(self, user_id: UUID, paper_id: UUID, *, lock: bool = False) -> PastPaper:
        paper = await self.papers.get(paper_id, user_id=user_id, lock=lock)
        if paper is None:
            raise NotFound("Past paper not found")
        await self.access.get_access(user_id, paper.course_id)
        return paper

    async def _ensure_can_upload(self, user: CurrentUser) -> None:
        if user.is_admin:
            return
        profile = await self.accounts.get_profile(user.id)
        tz = ZoneInfo(profile.timezone if profile and profile.timezone else DEFAULT_TZ)
        since = datetime.combine(self.clock.now().astimezone(tz).date(), time(), tzinfo=tz)
        if await self.papers.created_since(user.id, since) >= self.daily_limit:
            raise QuotaExceeded(
                f"You've uploaded {self.daily_limit} old exams today, the daily limit. "
                "You can upload more after midnight."
            )

    async def _out(self, papers: list[PastPaper], user_id: UUID) -> list[PastPaperOut]:
        ids = [p.id for p in papers]
        stats = await self.papers.slot_stats(ids, user_id)
        taken = await self.papers.exams_taken(ids, user_id)
        return [
            paper_out(p, stats.get(p.id, {}), taken.get(p.id, 0), self.is_busy(p.id))
            for p in papers
        ]


def paper_out(paper: PastPaper, stats: dict, exams_taken: int, busy: bool) -> PastPaperOut:
    """stats: per slot, (questions written, not given to the student yet)."""
    slots = paper.questions or []
    ready = [i for i in range(len(slots)) if stats.get(i, (0, 0))[0] > 0]
    counts: dict[str, int] = {}
    for i in ready:
        counts[slots[i]["type"]] = counts.get(slots[i]["type"], 0) + 1
    return PastPaperOut(
        id=paper.id,
        course_id=paper.course_id,
        status=paper.status,
        error=paper.error,
        title=paper.title or paper.file_name,
        file_name=paper.file_name,
        pages=sum(f.get("pages", 1) for f in paper.files),
        created_at=paper.created_at,
        duration_minutes=paper.duration_minutes,
        suggested_minutes=paper_minutes(
            paper.duration_minutes,
            paper.total_marks,
            [slots[i].get("marks") for i in ready],
            len(slots),
            paper.other_questions,
        ),
        style=list(paper.style or []),
        other_questions=paper.other_questions,
        question_count=len(slots),
        ready_count=len(ready),
        type_counts=counts,
        slots=[
            PaperSlotOut(
                number=s.get("number") or str(i + 1),
                type=s["type"],
                idea=s.get("idea") or "",
                missing=bool(s.get("missing")),
                ready=i in ready,
            )
            for i, s in enumerate(slots)
        ],
        exams_taken=exams_taken,
        busy=busy or paper.status in ("reading", "writing"),
    )
