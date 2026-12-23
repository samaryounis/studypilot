"""ExamService (L4): mock exams (spec §4.9, F14).

The student picks the time, how many questions of each type, and the parts
of the course: roadmap topics, or whole files that have no topics yet. Or
the exam is like one of the student's past papers (F14b): a question written
like each of the paper's, in the paper's order (create_from_paper). Parts
get questions in proportion to their slides; each part's questions come from
the shared bank like a quiz's (new ones first, writing missing ones with the
AI). The questions are copied into the exam, so it never changes afterwards.

While it runs: no answers shown, each answer saves as the student goes, and
the clock is the server's, so refreshing the page never resets it.
Submitting, or the time running out, grades everything at once by code,
stores the answers like quiz answers (mastery, review), and gives the
results per topic.
"""

from collections import Counter
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

from app.ai.rag.citations import CitationBuilder
from app.core.clock import Clock
from app.core.errors import AIUnavailable, Conflict, NotFound, ValidationFailed
from app.core.types import GradeOutcome
from app.db.models import Exam, ExamItem, Material, Question
from app.domain.exam_builder import GRACE_SEC, allocate, deal_types
from app.domain.mastery import is_missed
from app.repositories.attempt_repo import AttemptRepository
from app.repositories.chunk_repo import ChunkRepository
from app.repositories.exam_repo import ExamRepository
from app.repositories.material_repo import MaterialRepository
from app.repositories.past_paper_repo import PastPaperRepository
from app.repositories.topic_repo import TopicRepository
from app.schemas.common import CitationOut
from app.schemas.exam import (
    ExamAnswerSave,
    ExamCreate,
    ExamHistoryItem,
    ExamItemOut,
    ExamItemResultOut,
    ExamOut,
    TopicScoreOut,
)
from app.services.access_service import AccessService
from app.services.grading_service import GradingService
from app.services.quiz_service import QuizService
from app.services.review_service import ReviewService

TIME_UP = "Time is up for this exam."
SUBMITTED = "This exam is already submitted."
ONE_AT_A_TIME = "You have an exam running for this course. Finish it first."
NO_FILES = "Upload a file in Materials first. You can take an exam once it shows “Ready”."
NOTHING_PICKED = "Pick at least one topic."
NO_QUESTIONS = "Couldn't write questions for this exam. Please try again in a minute."
PAPER_NOT_READY = "The questions for this exam are still being written. Try again in a moment."


@dataclass(frozen=True)
class _Part:
    """A topic, or a whole file without topics: questions are shared out
    over these."""

    topic_id: UUID | None
    name: str
    material: Material
    page_from: int | None
    page_to: int | None
    slides: int  # the ones with enough text to ask about


class ExamService:
    def __init__(
        self,
        *,
        exams: ExamRepository,
        topics: TopicRepository,
        materials: MaterialRepository,
        chunks: ChunkRepository,
        attempts: AttemptRepository,
        quizzes: QuizService,
        grading: GradingService,
        access: AccessService,
        clock: Clock,
        reviews: ReviewService | None = None,
        citations: CitationBuilder | None = None,
        papers: PastPaperRepository | None = None,
    ):
        self.papers = papers
        self.exams = exams
        self.topics = topics
        self.materials = materials
        self.chunks = chunks
        self.attempts = attempts
        self.quizzes = quizzes
        self.grading = grading
        self.access = access
        self.clock = clock
        self.reviews = reviews
        self.citations = citations or CitationBuilder()

    # ---- use cases -------------------------------------------------------

    async def create(self, user_id: UUID, req: ExamCreate) -> ExamOut:
        await self.access.get_access(user_id, req.course_id)
        if await self.access.in_exam(user_id, req.course_id):
            raise Conflict(ONE_AT_A_TIME)
        parts = await self._parts(req)
        plan = QuizService.type_plan(req.total, None, req.counts)  # types spread out
        shares = allocate([(i, p.slides) for i, p in enumerate(parts)], req.total)
        dealt = deal_types(plan, [(i, shares[i]) for i in range(len(parts))])

        items: list[ExamItem] = []
        used: set[UUID] = set()
        for i, part in enumerate(parts):
            if not dealt[i]:
                continue
            chunks = await self.chunks.list_for_range(
                part.material.id, part.page_from, part.page_to
            )
            if not chunks:
                continue
            for question in await self.quizzes.questions_for(
                user_id, part.material, chunks, dealt[i], unseen_first=True
            ):
                if question.id in used:  # a slide on the edge of two topics
                    continue
                used.add(question.id)
                items.append(
                    ExamItem(
                        position=len(items) + 1,
                        question_id=question.id,
                        topic_id=part.topic_id,
                        topic_name=part.name[:160],
                        question_snapshot=_snapshot(question),
                    )
                )
        if not items:
            raise AIUnavailable(NO_QUESTIONS)

        started = self.clock.now()  # the clock starts once the questions are ready
        exam = await self.exams.create(
            Exam(
                user_id=user_id,
                course_id=req.course_id,
                duration_minutes=req.duration_minutes,
                type_counts=req.counts,
                topic_ids=req.topic_ids or [],
                material_ids=req.material_ids or [],
                started_at=started,
                ends_at=started + timedelta(minutes=req.duration_minutes),
                max_score=len(items),
            ),
            items,
        )
        return await self._out(exam)

    async def create_from_paper(
        self, user_id: UUID, paper_id: UUID, duration_minutes: int
    ) -> ExamOut:
        """An exam like a past paper: per question of the paper, one written
        like it (one the student hasn't had yet, when there is one), in the
        paper's order. Questions whose idea isn't in the files are left out."""
        paper = await self.papers.get(paper_id, user_id=user_id) if self.papers else None
        if paper is None:
            raise NotFound("Past paper not found")
        await self.access.get_access(user_id, paper.course_id)
        if await self.access.in_exam(user_id, paper.course_id):
            raise Conflict(ONE_AT_A_TIME)
        if paper.status != "ready":
            raise Conflict(PAPER_NOT_READY)
        picks = await self.papers.pick(paper.id, user_id)
        where = await self._topics_of([q.chunk_id for q in picks.values()], paper.course_id)
        items: list[ExamItem] = []
        for slot in sorted(picks):
            question = picks[slot]
            topic_id, topic_name = where.get(question.chunk_id, (None, paper.file_name))
            items.append(
                ExamItem(
                    position=len(items) + 1,
                    question_id=question.id,
                    topic_id=topic_id,
                    topic_name=topic_name[:160],
                    question_snapshot=_snapshot(question),
                )
            )
        if not items:
            raise AIUnavailable(NO_QUESTIONS)

        started = self.clock.now()
        exam = await self.exams.create(
            Exam(
                user_id=user_id,
                course_id=paper.course_id,
                duration_minutes=duration_minutes,
                type_counts=dict(Counter(i.question_snapshot["type"] for i in items)),
                topic_ids=[],
                material_ids=[],
                started_at=started,
                ends_at=started + timedelta(minutes=duration_minutes),
                max_score=len(items),
                past_paper_id=paper.id,
                paper_title=(paper.title or paper.file_name)[:200],
            ),
            items,
        )
        return await self._out(exam)

    async def get(self, user_id: UUID, exam_id: UUID) -> ExamOut:
        """The exam as it stands; one whose time ran out is graded first."""
        exam = await self._load(user_id, exam_id)
        if exam.status == "in_progress" and self._time_is_up(exam):
            exam = await self._finish(user_id, exam_id, ended_by="time")
        return await self._out(exam)

    async def save_answer(
        self, user_id: UUID, exam_id: UUID, item_id: UUID, req: ExamAnswerSave
    ) -> None:
        """Autosave of one question's answer and flag. Locks the exam, so an
        answer can't slip in while the exam is being graded."""
        exam = await self._load(user_id, exam_id, lock=True)
        if exam.status != "in_progress":
            raise Conflict(SUBMITTED)
        if self._time_is_up(exam):
            raise Conflict(TIME_UP)
        item = await self.exams.item(exam.id, item_id)
        if item is None:
            raise NotFound("Question not found in this exam")
        kind = item.question_snapshot["type"]
        options = len(item.question_snapshot.get("options") or [])
        if kind == "multi":
            if req.selected_index is not None:
                raise ValidationFailed("Use selected_indexes for a multiple-answer question")
            picked = sorted(set(req.selected_indexes or [])) or None
            if picked and picked[-1] >= options:
                raise ValidationFailed("selected_indexes is out of range")
            item.selected_index, item.selected_indexes = None, picked
        else:
            if req.selected_indexes is not None:
                raise ValidationFailed("selected_indexes is for multiple-answer questions")
            if req.selected_index is not None and req.selected_index >= options:
                raise ValidationFailed("selected_index is out of range")
            item.selected_index, item.selected_indexes = req.selected_index, None
        item.flagged = req.flagged
        item.answered_at = self.clock.now() if _answered(item) else None
        await self.exams.flush()

    async def submit(self, user_id: UUID, exam_id: UUID) -> ExamOut:
        """Grade and show the results. Safe to call twice."""
        exam = await self._load(user_id, exam_id)
        if exam.status == "in_progress":
            # From the end on it's the time's doing, grace or not: the page
            # hands the exam in by itself when its clock reaches 0.
            ended_by = "time" if self.clock.now() >= exam.ends_at else "student"
            exam = await self._finish(user_id, exam_id, ended_by=ended_by)
        return await self._out(exam)

    async def history(self, user_id: UUID, course_id: UUID | None) -> list[ExamHistoryItem]:
        """Newest first. Exams whose time ran out are graded on the way."""
        if course_id is not None:
            await self.access.get_access(user_id, course_id)
        exams = await self.exams.list_for_user(user_id, course_id)
        for n, exam in enumerate(exams):
            if exam.status == "in_progress" and self._time_is_up(exam):
                exams[n] = await self._finish(user_id, exam.id, ended_by="time")
        counts = await self.exams.answered_counts([e.id for e in exams])
        return [
            ExamHistoryItem(
                id=e.id,
                course_id=e.course_id,
                status=e.status,
                started_at=e.started_at,
                ends_at=e.ends_at,
                duration_minutes=e.duration_minutes,
                question_count=counts.get(e.id, (e.max_score, 0))[0],
                answered=counts.get(e.id, (0, 0))[1],
                ended_by=e.ended_by,
                score=e.score,
                max_score=e.max_score,
                pct=_pct(e),
                past_paper_id=e.past_paper_id,
                paper_title=e.paper_title,
            )
            for e in exams
        ]

    async def material_ids(self, user_id: UUID, exam_id: UUID) -> list[UUID]:
        """The files the exam's questions came from (for the question top-up)."""
        exam = await self._load(user_id, exam_id)
        chunk_ids = {
            UUID(i.question_snapshot["chunk_id"])
            for i in await self.exams.items(exam.id)
            if i.question_snapshot.get("chunk_id")
        }
        return await self.chunks.material_ids(chunk_ids)

    async def close_overdue(self) -> int:
        """For the minute loop: grade the exams whose time ran out while
        nobody had them open."""
        overdue = await self.exams.overdue(self.clock.now() - timedelta(seconds=GRACE_SEC))
        for exam in overdue:
            await self._grade(exam, ended_by="time")
        return len(overdue)

    # ---- building --------------------------------------------------------

    async def _parts(self, req: ExamCreate) -> list[_Part]:
        """The course's topics in roadmap order, then the files that have no
        topics yet; only the ones picked, when the student picked."""
        ready = await self.materials.list_for_course(req.course_id, status="ready")
        if not ready:
            raise ValidationFailed(NO_FILES)
        files = {m.id: m for m in ready}
        pages = await self.topics.quizzable_pages(req.course_id)
        parts: list[_Part] = []
        for topic, _ in await self.topics.list_for_course(req.course_id):
            material = files.get(topic.material_id)
            if material is None:
                continue
            slides = sum(
                1 for p in pages.get(material.id, ()) if topic.page_from <= p <= topic.page_to
            )
            parts.append(
                _Part(topic.id, topic.name, material, topic.page_from, topic.page_to, slides)
            )
        with_topics = {p.material.id for p in parts}
        for material in ready:
            if material.id not in with_topics:
                slides = len(pages.get(material.id, ()))
                parts.append(_Part(None, material.file_name, material, None, None, slides))

        if req.topic_ids is None and req.material_ids is None:
            return parts
        topics, whole_files = set(req.topic_ids or ()), set(req.material_ids or ())
        chosen = [p for p in parts if p.topic_id in topics or p.material.id in whole_files]
        if not chosen:
            raise ValidationFailed(NOTHING_PICKED)
        return chosen

    async def _topics_of(
        self, chunk_ids: list[UUID | None], course_id: UUID
    ) -> dict[UUID, tuple[UUID | None, str]]:
        """The roadmap topic each slide is in, for the results per topic;
        the file's name for a file without topics."""
        chunks = await self.chunks.get_many([c for c in set(chunk_ids) if c is not None])
        by_file: dict[UUID, list] = {}
        for topic, _ in await self.topics.list_for_course(course_id):
            by_file.setdefault(topic.material_id, []).append(topic)
        files: dict[UUID, str] = {}
        out: dict[UUID, tuple[UUID | None, str]] = {}
        for chunk in chunks:
            topic = next(
                (
                    t
                    for t in by_file.get(chunk.material_id, ())
                    if t.page_from <= chunk.page_start <= t.page_to
                ),
                None,
            )
            if topic is not None:
                out[chunk.id] = (topic.id, topic.name)
                continue
            if chunk.material_id not in files:
                material = await self.materials.get(chunk.material_id)
                files[chunk.material_id] = material.file_name if material else "Other"
            out[chunk.id] = (None, files[chunk.material_id])
        return out

    # ---- grading ---------------------------------------------------------

    async def _finish(self, user_id: UUID, exam_id: UUID, *, ended_by: str) -> Exam:
        """Lock, then grade unless another request already did."""
        exam = await self._load(user_id, exam_id, lock=True)
        if exam.status == "in_progress":
            await self._grade(exam, ended_by=ended_by)
        return exam

    async def _grade(self, exam: Exam, *, ended_by: str) -> None:
        """Every question at once, by code (choice questions only). Answered
        ones are stored as attempts, so mastery and review learn from the
        exam like from a quiz; unanswered ones score 0."""
        now = self.clock.now()
        total = 0.0
        for item in await self.exams.items(exam.id):
            snapshot = item.question_snapshot
            if not _answered(item):
                item.verdict, item.score = "wrong", 0.0
                item.explanation = snapshot.get("explanation") or ""
                continue
            outcome = await self.grading.grade(
                _question(snapshot),
                selected_index=item.selected_index,
                selected_indexes=item.selected_indexes,
                answer_text=None,
                source=None,
                source_label="",
            )
            item.verdict, item.score, item.explanation = (
                outcome.verdict,
                outcome.score,
                outcome.explanation,
            )
            total += outcome.score
            if item.question_id is not None:  # still in the bank
                await self._record(exam, item, outcome, now)
        exam.score = round(total, 2)
        exam.status = "graded"
        exam.ended_by = ended_by
        exam.submitted_at = now if ended_by == "student" else min(now, exam.ends_at)
        await self.exams.flush()

    async def _record(self, exam: Exam, item: ExamItem, outcome: GradeOutcome, now) -> None:
        await self.attempts.add(
            user_id=exam.user_id,
            question_id=item.question_id,
            outcome=outcome,
            exam_item_id=item.id,
            selected_index=item.selected_index,
            selected_indexes=item.selected_indexes,
            context="exam",
            answered_at=min(item.answered_at or now, now),
        )
        if self.reviews is not None and is_missed(outcome.verdict):
            # Like a missed quiz answer: it comes back in review tomorrow.
            await self.reviews.add_missed_question(exam.user_id, item.question_id, exam.course_id)

    # ---- output ----------------------------------------------------------

    async def _out(self, exam: Exam) -> ExamOut:
        items = await self.exams.items(exam.id)
        graded = exam.status == "graded"
        sources: dict[str, CitationOut | None] = {}
        out = []
        for item in items:
            result = None
            if graded:
                chunk_id = item.question_snapshot.get("chunk_id")
                if chunk_id and chunk_id not in sources:
                    sources[chunk_id] = await self._citation(UUID(chunk_id))
                result = _result(item, sources.get(chunk_id) if chunk_id else None)
            out.append(_item_out(item, result))
        return ExamOut(
            id=exam.id,
            course_id=exam.course_id,
            status=exam.status,
            duration_minutes=exam.duration_minutes,
            started_at=exam.started_at,
            ends_at=exam.ends_at,
            server_time=self.clock.now(),
            submitted_at=exam.submitted_at,
            ended_by=exam.ended_by,
            answered=sum(1 for i in items if _answered(i)),
            score=exam.score,
            max_score=exam.max_score,
            pct=_pct(exam),
            per_topic=_per_topic(items) if graded else [],
            items=out,
            past_paper_id=exam.past_paper_id,
            paper_title=exam.paper_title,
        )

    async def _citation(self, chunk_id: UUID) -> CitationOut | None:
        """The slide a question came from, while its file is still there."""
        chunk = await self.chunks.get(chunk_id)
        if chunk is None:
            return None
        material = await self.materials.get(chunk.material_id)
        if material is None or material.deleted_at is not None:
            return None
        return CitationOut(**self.citations.for_chunk(chunk, material.file_name).__dict__)

    # ---- helpers ---------------------------------------------------------

    async def _load(self, user_id: UUID, exam_id: UUID, *, lock: bool = False) -> Exam:
        exam = await self.exams.get(exam_id, user_id=user_id, lock=lock)
        if exam is None:
            raise NotFound("Exam not found")
        return exam

    def _time_is_up(self, exam: Exam) -> bool:
        return self.clock.now() > exam.ends_at + timedelta(seconds=GRACE_SEC)


def _snapshot(q: Question) -> dict:
    """What the exam needs from a question, copied so it never changes."""
    return {
        "type": q.type,
        "question": q.question,
        "options": list(q.options or []),
        "correct_index": q.correct_index,
        "correct_indexes": list(q.correct_indexes) if q.correct_indexes else None,
        "explanation": q.explanation,
        "reference_answer": q.reference_answer,
        "difficulty": q.difficulty,
        "chunk_id": str(q.chunk_id) if q.chunk_id else None,
    }


def _question(snapshot: dict) -> Question:
    """A stand-in question for grading (never saved)."""
    return Question(
        type=snapshot["type"],
        question=snapshot["question"],
        options=snapshot.get("options"),
        correct_index=snapshot.get("correct_index"),
        correct_indexes=snapshot.get("correct_indexes"),
        reference_answer=snapshot.get("reference_answer") or "",
        key_points=[],
        explanation=snapshot.get("explanation") or "",
    )


def _answered(item: ExamItem) -> bool:
    return item.selected_index is not None or bool(item.selected_indexes)


def _correct_answer(snapshot: dict) -> str:
    options = snapshot.get("options") or []
    if snapshot.get("correct_indexes"):
        return "; ".join(options[i] for i in snapshot["correct_indexes"])
    if snapshot.get("correct_index") is not None and options:
        return options[snapshot["correct_index"]]
    return snapshot.get("reference_answer") or ""


def _your_answer(item: ExamItem) -> str | None:
    options = item.question_snapshot.get("options") or []
    if item.selected_indexes:
        return "; ".join(options[i] for i in item.selected_indexes)
    if item.selected_index is not None:
        return options[item.selected_index]
    return None


def _result(item: ExamItem, citation: CitationOut | None) -> ExamItemResultOut:
    snapshot = item.question_snapshot
    multi = snapshot["type"] == "multi"
    return ExamItemResultOut(
        verdict=item.verdict or "wrong",
        score=item.score or 0.0,
        explanation=item.explanation or "",
        correct_answer=_correct_answer(snapshot),
        your_answer=_your_answer(item),
        correct_index=None if multi else snapshot.get("correct_index"),
        correct_indexes=snapshot.get("correct_indexes") if multi else None,
        citation=citation,
        answered=_answered(item),
    )


def _item_out(item: ExamItem, result: ExamItemResultOut | None) -> ExamItemOut:
    snapshot = item.question_snapshot
    return ExamItemOut(
        id=item.id,
        position=item.position,
        type=snapshot["type"],
        question=snapshot["question"],
        options=snapshot.get("options") or [],
        topic=item.topic_name,
        selected_index=item.selected_index,
        selected_indexes=item.selected_indexes,
        flagged=item.flagged,
        result=result,
    )


def _pct(exam: Exam) -> float | None:
    if exam.score is None or not exam.max_score:
        return None
    return round(exam.score / exam.max_score, 4)


def _per_topic(items: list[ExamItem]) -> list[TopicScoreOut]:
    """In exam order (the roadmap's)."""
    groups: dict[tuple[UUID | None, str], list[ExamItem]] = {}
    for item in items:
        groups.setdefault((item.topic_id, item.topic_name), []).append(item)
    out = []
    for (topic_id, name), group in groups.items():
        score = round(sum(i.score or 0.0 for i in group), 2)
        out.append(
            TopicScoreOut(
                topic_id=topic_id,
                name=name,
                score=score,
                max_score=len(group),
                pct=round(score / len(group), 4),
            )
        )
    return out
