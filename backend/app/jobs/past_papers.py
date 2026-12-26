"""Background work on a past paper (F14b): the AI reads its pages (P11),
then writes a question like each of its choice questions (P12).

For each of the paper's questions ("slots"), the course's slides are
searched for its idea. A slot whose idea isn't in the files is marked
missing and left out of exams (looked for again when the student asks, after
uploading more lectures). The others get a new question each, written in
small batches, a few AI calls at a time.

After each exam like the paper, the slots it used get another new question
(top_up), so the next exam asks new ones. Never raises: a background job.
"""

import asyncio
import logging
from dataclasses import replace
from uuid import UUID

from fastapi import FastAPI

from app.ai.embeddings import embed_queries
from app.ai.generators.answer_checker import AnswerChecker
from app.ai.generators.past_paper_reader import PastPaperReader
from app.ai.generators.styled_question_generator import (
    SlotRequest,
    StyledBatch,
    StyledQuestionGenerator,
)
from app.ai.guards import clamp_text
from app.ai.prompt_registry import PromptRegistry
from app.ai.rag.retriever import HybridRetriever, passes_gate
from app.core.clock import Clock
from app.core.errors import AIUnavailable
from app.core.types import QuestionDraft
from app.db.session import session_scope
from app.ingestion.paper_files import PaperFile
from app.repositories.chunk_repo import ChunkRepository
from app.repositories.past_paper_repo import PastPaperRepository
from app.repositories.question_repo import QuestionRepository
from app.services import quiz_service

logger = logging.getLogger(__name__)

SLOTS_PER_CALL = 5  # old questions per AI call (each with its own slides)
# A question that fails the checks (a wrong key, the old one reworded) is
# written again, up to this many more times; then the slot waits for the
# next top-up.
EXTRA_TRIES = 2
SOURCES_PER_SLOT = 3
CONCURRENCY = 3  # AI calls at once (free-tier rate limits)

READ_FAILED = "The AI couldn't read this exam right now. Press Try again in a minute."
NO_CHOICE = (
    "No choice questions found (multiple choice, true or false, choose all). "
    "Is this an exam paper? Photos must show the questions clearly."
)
ONLY_WRITTEN = (
    "This exam has only written questions. Exams here use choice questions: "
    "multiple choice, true or false, and choose all."
)
NOT_COVERED = (
    "None of this exam's questions are about the files in this course. "
    "Upload the lectures it covers, then press Try again."
)
WRITE_FAILED = "The AI is busy and couldn't write the questions. Press Try again in a minute."

_running: set[UUID] = set()  # one job per paper at a time


def is_busy(paper_id: UUID) -> bool:
    return paper_id in _running


async def run_paper(app: FastAPI, paper_id: UUID, *, top_up: bool = False) -> None:
    """Read the paper if it waits to be read, then write the questions it
    still needs. top_up: after an exam, only replace the questions it used."""
    if paper_id in _running:
        return
    _running.add(paper_id)
    try:
        if not top_up:
            await _read(app, paper_id)
        await _write(app, paper_id, top_up=top_up)
    except Exception:
        logger.exception("Past paper %s: the job failed", paper_id)
        await _fail(app, paper_id, ("reading", "writing"), WRITE_FAILED)
    finally:
        _running.discard(paper_id)


async def resume_unfinished(app: FastAPI) -> None:
    """At startup: papers a restart interrupted."""
    async with session_scope(app.state.session_factory) as session:
        ids = await PastPaperRepository(session).unfinished_ids()
    for paper_id in ids:
        await run_paper(app, paper_id)


# ---- reading -------------------------------------------------------------


async def _read(app: FastAPI, paper_id: UUID) -> None:
    factory = app.state.session_factory
    async with session_scope(factory) as session:
        paper = await PastPaperRepository(session).get(paper_id)
        if paper is None or paper.status != "reading":
            return
        stored, course_id = list(paper.files), paper.course_id
    files = [
        PaperFile(await app.state.storage.download(f["path"]), f["mime"], f.get("pages", 1))
        for f in stored
    ]
    reader = PastPaperReader(app.state.llm, PromptRegistry())
    try:
        reading = await _again_when_busy(lambda: reader.read(files, course_id=course_id))
    except AIUnavailable:
        await _fail(app, paper_id, ("reading",), READ_FAILED)
        return
    if not reading.slots:
        why = ONLY_WRITTEN if reading.other_questions else NO_CHOICE
        await _fail(app, paper_id, ("reading",), why)
        return
    async with session_scope(factory) as session:
        paper = await PastPaperRepository(session).get(paper_id, lock=True)
        if paper is None or paper.status != "reading":
            return  # deleted meanwhile
        paper.title = reading.title
        paper.duration_minutes = reading.duration_minutes
        paper.total_marks = reading.total_marks
        paper.style = reading.style
        paper.other_questions = reading.other_questions
        paper.questions = reading.slots
        paper.model, paper.prompt_version = reading.model, reading.prompt_version
        paper.read_at = Clock().now()
        paper.status, paper.error = "writing", None


# ---- writing -------------------------------------------------------------


async def _write(app: FastAPI, paper_id: UUID, *, top_up: bool) -> None:
    factory = app.state.session_factory
    async with session_scope(factory) as session:
        repo = PastPaperRepository(session)
        paper = await repo.get(paper_id)
        if paper is None or paper.status != ("ready" if top_up else "writing"):
            return
        user_id, course_id, style = paper.user_id, paper.course_id, list(paper.style)
        slots = list(paper.questions)
        stats = (await repo.slot_stats([paper_id], user_id)).get(paper_id, {})
        written = await repo.slot_texts(paper_id)
    # A slot needs a question when it has none the student hasn't been given.
    need = [i for i in range(len(slots)) if stats.get(i, (0, 0))[1] == 0]

    requests, not_found = await _find_slides(app, course_id, slots, need, written)
    drafts, failed = await _generate(app, paper_id, requests, style)
    if drafts:
        async with session_scope(factory) as session:
            if await PastPaperRepository(session).get(paper_id) is None:
                return  # deleted while the AI wrote
            await QuestionRepository(session).insert_many(course_id, drafts)

    got = {d.paper_slot for d in drafts}
    asked = {r.slot for r in requests} - failed  # the AI looked at these
    async with session_scope(factory) as session:
        repo = PastPaperRepository(session)
        paper = await repo.get(paper_id, lock=True)
        if paper is None:
            return
        updated = []
        for i, slot in enumerate(paper.questions):
            slot = dict(slot)
            if i in got:
                slot["missing"] = False
            elif i in not_found or i in asked:
                # Not in the slides; or the AI found its slides don't cover it.
                slot["missing"] = stats.get(i, (0, 0))[0] == 0
            updated.append(slot)
        paper.questions = updated  # a new list, so the JSON column is saved
        if paper.status == "writing":
            has_any = got or any(total for total, _ in stats.values())
            if has_any:
                paper.status, paper.error = "ready", None
            else:
                paper.status = "failed"
                paper.error = WRITE_FAILED if failed else NOT_COVERED


async def _find_slides(
    app: FastAPI, course_id: UUID, slots: list[dict], need: list[int], written: dict
) -> tuple[list[SlotRequest], set[int]]:
    """The slides about each slot's idea, found by the same search as the
    tutor's (and the same relevance gate)."""
    if not need:
        return [], set()
    queries = [
        clamp_text(" ".join([slots[i]["idea"], slots[i]["question"], *slots[i]["options"]]), 1000)
        for i in need
    ]
    vectors = await _again_when_busy(lambda: embed_queries(app.state.embedder, queries))
    requests, not_found = [], set()
    min_similarity = app.state.settings.relevance_min_similarity
    async with session_scope(app.state.session_factory) as session:
        retriever = HybridRetriever(ChunkRepository(session), app.state.embedder)
        for i, query, vector in zip(need, queries, vectors, strict=True):
            found = await retriever.retrieve(
                query, [course_id], top_k=SOURCES_PER_SLOT, query_vector=vector
            )
            if not passes_gate(found, min_similarity):
                not_found.add(i)
                continue
            s = slots[i]
            requests.append(
                SlotRequest(
                    slot=i,
                    type=s["type"],
                    question=s["question"],
                    options=list(s["options"]),
                    idea=s["idea"],
                    pattern=s.get("pattern") or "",
                    sources=found.chunks,
                    avoid=written.get(i, []),
                )
            )
    return requests, not_found


async def _generate(
    app: FastAPI, paper_id: UUID, requests: list[SlotRequest], style: list[str]
) -> tuple[list[QuestionDraft], set[int]]:
    """Every request's question, SLOTS_PER_CALL per AI call; and the slots
    that got none for a reason other than their slides: the call failed (the
    AI busy even after waiting), or the question failed the checks twice
    (e.g. the old question reworded)."""
    prompts = PromptRegistry()
    checker = AnswerChecker(app.state.llm, prompts)
    generator = StyledQuestionGenerator(app.state.llm, prompts, checker=checker)
    gate = asyncio.Semaphore(CONCURRENCY)

    async def run(batch: list[SlotRequest]) -> StyledBatch:
        async with gate:
            return await _again_when_busy(lambda: generator.generate(batch, style, paper_id))

    async def write(todo: list[SlotRequest]):
        batches = [todo[i : i + SLOTS_PER_CALL] for i in range(0, len(todo), SLOTS_PER_CALL)]
        results = await asyncio.gather(*(run(b) for b in batches), return_exceptions=True)
        drafts: list[QuestionDraft] = []
        failed: set[int] = set()
        rejected: dict[int, list[str]] = {}
        for batch, result in zip(batches, results, strict=True):
            if isinstance(result, BaseException):
                if not isinstance(result, AIUnavailable):
                    logger.error("Past paper %s: writing failed", paper_id, exc_info=result)
                failed |= {r.slot for r in batch}
                continue
            drafts += result.drafts
            rejected |= result.rejected
        return drafts, failed, rejected

    drafts, failed, rejected = await write(requests)
    for _ in range(EXTRA_TRIES):
        if not rejected:
            break
        # Again for those, with the dropped questions as "already asked".
        requests = [
            replace(r, avoid=list(dict.fromkeys([*r.avoid, *rejected[r.slot]])))
            for r in requests
            if r.slot in rejected
        ]
        more, failed_again, rejected = await write(requests)
        drafts += more
        # One that now finds its slides "don't cover" the idea gave up: the
        # first try found they do.
        failed |= {r.slot for r in requests} - {d.paper_slot for d in more} - set(rejected)
    return drafts, failed | set(rejected)


# ---- helpers -------------------------------------------------------------


async def _again_when_busy(call):
    """The AI is often busy for a few seconds: wait and ask again."""
    for delay in (*quiz_service.RETRY_DELAYS, None):
        try:
            return await call()
        except AIUnavailable:
            if delay is None:
                raise
            await asyncio.sleep(delay)
    raise AssertionError("unreachable")


async def _fail(app: FastAPI, paper_id: UUID, while_status: tuple[str, ...], error: str) -> None:
    try:
        async with session_scope(app.state.session_factory) as session:
            paper = await PastPaperRepository(session).get(paper_id, lock=True)
            if paper is not None and paper.status in while_status:
                paper.status, paper.error = "failed", error
    except Exception:
        logger.exception("Past paper %s: couldn't save the failure", paper_id)
