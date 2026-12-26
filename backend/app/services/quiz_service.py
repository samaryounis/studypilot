"""QuizService (L3): "Quiz me on these slides", answer, finish.

A quiz covers one file (optionally a page range) or several files of a
course. With several files the questions are shared out evenly and mixed.
Questions come from the shared bank first (previously wrong, then unseen, then
the rest); missing ones are generated with P5 and saved to the bank for the
whole class.
"""

import asyncio
from collections import Counter
from datetime import timedelta
from uuid import UUID

from app.ai.generators.question_generator import QuestionGenerator
from app.ai.rag.citations import CitationBuilder
from app.core.clock import Clock
from app.core.errors import AIUnavailable, Conflict, NotFound, ValidationFailed
from app.core.types import QuestionDraft, ScoredChunk
from app.db.models import Attempt, Chunk, Material, Question, QuizItem
from app.domain.mastery import is_missed
from app.domain.scoring import quiz_score
from app.repositories.attempt_repo import AttemptRepository
from app.repositories.chunk_repo import ChunkRepository
from app.repositories.material_repo import MaterialRepository
from app.repositories.question_repo import QuestionRepository
from app.repositories.quiz_repo import QuizRepository
from app.schemas.common import CitationOut
from app.schemas.progress import ReviewQuizCreate
from app.schemas.quiz import (
    MAX_QUIZ_QUESTIONS,
    AnswerFeedbackOut,
    AnswerSubmit,
    ExtraTimeRequest,
    ItemResultOut,
    ItemScoreOut,
    QuizCreate,
    QuizFinishOut,
    QuizItemOut,
    QuizOut,
    QuizTimeOut,
)
from app.services.access_service import AccessService
from app.services.grading_service import GradingService
from app.services.review_service import ReviewService

# Multiple choice only, unless a caller asks for other types (the student
# chose this over the spec's mix of MCQ and short answers).
DEFAULT_MIX = ["mcq"]
MIN_GENERATE = 3  # a few spares for the bank when only one or two are missing
MAX_GENERATE = MAX_QUIZ_QUESTIONS + MIN_GENERATE
GENERATION_TOKEN_BUDGET = 6000  # slide text per AI call (one "window")
MAX_PER_CALL = 10  # questions per AI call: longer outputs get worse and slower
GENERATION_CONCURRENCY = 3  # AI calls at once (free-tier rate limits)
EXTRA_CALLS = 2  # retries per window when calls come back short
GRACE_SEC = 30  # a timed quiz still takes answers this long after its deadline
TIME_UP = "Time is up for this quiz."
NOTHING_TO_REVIEW = "Nothing to review yet: every answer so far is right."
RETRY_DELAYS = (3, 8)  # seconds to wait before asking a busy AI again
SHORT_OF_TYPES = (
    "The AI is busy and couldn't write all the questions you asked for. "
    "Please try again in a minute."
)


class QuizService:
    def __init__(
        self,
        *,
        quizzes: QuizRepository,
        questions: QuestionRepository,
        attempts: AttemptRepository,
        materials: MaterialRepository,
        chunks: ChunkRepository,
        access: AccessService,
        grading: GradingService,
        generator: QuestionGenerator,
        clock: Clock,
        citations: CitationBuilder | None = None,
        reviews: ReviewService | None = None,
    ):
        self.reviews = reviews
        self.quizzes = quizzes
        self.questions = questions
        self.attempts = attempts
        self.materials = materials
        self.chunks = chunks
        self.access = access
        self.grading = grading
        self.generator = generator
        self.clock = clock
        self.citations = citations or CitationBuilder()

    # ---- use cases -------------------------------------------------------

    async def create_quiz(
        self,
        user_id: UUID,
        req: QuizCreate,
        *,
        source: str = "adhoc",
        prefer_difficulty: str | None = None,
    ) -> QuizOut:
        """source "session": a study session's section quiz. prefer_difficulty
        picks that difficulty first where the bank has a choice."""
        materials = [await self._load_material(user_id, mid) for mid in req.material_ids]
        if len({m.course_id for m in materials}) > 1:
            raise ValidationFailed("All files must be from the same course.")
        await self.access.ensure_not_in_exam(user_id, materials[0].course_id)
        busy = [m.file_name for m in materials if m.status != "ready"]
        if busy:
            raise Conflict(f"{', '.join(busy)} is still being processed. Try again in a moment.")

        limit = req.time_limit_minutes * 60 if req.time_limit_minutes else None
        plan = self.type_plan(req.count, req.types, req.counts)
        shares = self._share_plan(plan, len(materials))
        picked: list[list[Question]] = []
        for material, share in zip(materials, shares, strict=True):
            chunks = await self.chunks.list_for_range(material.id, req.page_from, req.page_to)
            if not chunks:
                if len(materials) == 1:
                    raise ValidationFailed("There are no slides with text in that range.")
                continue  # a file with no text: the others still make a quiz
            picked.append(
                await self.questions_for(
                    user_id, material, chunks, share, prefer_difficulty=prefer_difficulty
                )
            )
        selected = self._interleave(picked)
        if not selected:
            raise AIUnavailable("Couldn't write questions for these slides. Please try again.")

        quiz = await self.quizzes.create(
            user_id=user_id,
            course_id=materials[0].course_id,
            material_id=materials[0].id if len(materials) == 1 else None,
            material_ids=[m.id for m in materials],
            page_from=req.page_from,
            page_to=req.page_to,
            question_ids=[q.id for q in selected],
            source=source,
            time_limit_sec=limit,
            # The clock starts once the questions are written, not while waiting.
            deadline_at=self.clock.now() + timedelta(seconds=limit) if limit else None,
            started_at=self.clock.now(),
        )
        return await self.get_quiz(user_id, quiz.id)

    async def create_review_quiz(self, user_id: UUID, req: ReviewQuizCreate) -> QuizOut:
        """ "Quiz me on these": the questions the student missed last time, the
        most recent first. Asked again as they are, so a right answer now
        clears them from the review list."""
        await self.access.get_access(user_id, req.course_id)
        await self.access.ensure_not_in_exam(user_id, req.course_id)
        latest = await self.attempts.latest_per_question(user_id, req.course_id)
        missed = sorted(
            (a for a in latest if is_missed(a.verdict) and a.question_active and a.file_name),
            key=lambda a: a.answered_at,
            reverse=True,
        )[: req.count]
        if not missed:
            raise ValidationFailed(NOTHING_TO_REVIEW)

        files = list(dict.fromkeys(a.material_id for a in missed))
        limit = req.time_limit_minutes * 60 if req.time_limit_minutes else None
        quiz = await self.quizzes.create(
            user_id=user_id,
            course_id=req.course_id,
            material_id=files[0] if len(files) == 1 else None,
            material_ids=files,
            page_from=None,
            page_to=None,
            question_ids=[a.question_id for a in missed],
            time_limit_sec=limit,
            deadline_at=self.clock.now() + timedelta(seconds=limit) if limit else None,
            started_at=self.clock.now(),
        )
        return await self.get_quiz(user_id, quiz.id)

    async def questions_for(
        self,
        user_id: UUID,
        material: Material,
        chunks: list[Chunk],
        plan: list[str],
        *,
        unseen_first: bool = False,
        prefer_difficulty: str | None = None,
    ) -> list[Question]:
        """Questions on these slides of one file, one per plan position: from
        the bank, generating what is missing. Quizzes bring back missed
        questions first; mock exams (unseen_first) prefer new ones."""
        selected = await self._select_questions(
            user_id, chunks, plan, unseen_first, prefer_difficulty
        )
        missing = self._missing_types(plan, selected)
        if missing:
            failed = await self._ensure_supply(material, chunks, missing)
            selected = await self._select_questions(
                user_id, chunks, plan, unseen_first, prefer_difficulty
            )
            # Short of a type because the AI failed: say so, rather than
            # quietly serving another type in its place.
            if failed and self._missing_types(plan, selected):
                raise AIUnavailable(SHORT_OF_TYPES)
        return selected

    @staticmethod
    def _share_plan(plan: list[str], files: int) -> list[list[str]]:
        """Deals the positions out to the files in turn, so each file gets an
        equal share (the first ones one more) and a mix of question types."""
        return [plan[i::files] for i in range(files)]

    @staticmethod
    def _interleave(groups: list[list[Question]]) -> list[Question]:
        """File 1's first question, file 2's first, ..., then the second ones."""
        longest = max((len(g) for g in groups), default=0)
        return [g[i] for i in range(longest) for g in groups if i < len(g)]

    async def get_quiz(self, user_id: UUID, quiz_id: UUID) -> QuizOut:
        quiz = await self._load_quiz(user_id, quiz_id)
        items = await self.quizzes.items(quiz.id)
        attempts = await self.attempts.for_quiz_items([i.id for i, _ in items], user_id=user_id)
        out = []
        for item, question in items:
            attempt = attempts.get(item.id)
            finished = quiz.status == "finished"
            result = await self._item_result(question, attempt) if attempt or finished else None
            out.append(self._item_out(item, question, result))
        return QuizOut(
            id=quiz.id,
            course_id=quiz.course_id,
            material_id=quiz.material_id,
            material_ids=quiz.material_ids,
            page_from=quiz.page_from,
            page_to=quiz.page_to,
            status=quiz.status,
            score=quiz.score,
            items=out,
            time_limit_sec=quiz.time_limit_sec,
            deadline_at=quiz.deadline_at,
            server_time=self.clock.now(),
        )

    async def add_time(self, user_id: UUID, quiz_id: UUID, req: ExtraTimeRequest) -> QuizTimeOut:
        """Extra time for a timed quiz that is still running. Personal practice,
        so it is the student's call; it cannot bring back a quiz whose time ran
        out."""
        quiz = await self._load_quiz(user_id, quiz_id)
        if quiz.deadline_at is None:
            raise ValidationFailed("This quiz has no time limit.")
        if quiz.status == "finished" or self._time_is_up(quiz):
            raise Conflict(TIME_UP)
        now = self.clock.now()
        deadline = max(quiz.deadline_at, now) + timedelta(minutes=req.minutes)
        await self.quizzes.set_deadline(quiz.id, deadline)
        return QuizTimeOut(deadline_at=deadline, server_time=now)

    def _time_is_up(self, quiz) -> bool:
        """Past the deadline, give or take a short grace for the network: an
        answer sent in the last second still counts."""
        if quiz.deadline_at is None:
            return False
        return self.clock.now() > quiz.deadline_at + timedelta(seconds=GRACE_SEC)

    async def submit_answer(
        self, user_id: UUID, quiz_id: UUID, req: AnswerSubmit
    ) -> AnswerFeedbackOut:
        """Verify the item, grade it, store the attempt, return feedback with
        the source slide and the next question."""
        quiz = await self._load_quiz(user_id, quiz_id)
        if quiz.status == "finished":
            raise Conflict("This quiz is already finished.")
        if self._time_is_up(quiz):
            raise Conflict(TIME_UP)
        items = await self.quizzes.items(quiz.id)
        found = next(((i, q) for i, q in items if i.id == req.quiz_item_id), None)
        if found is None:
            raise NotFound("Question not found in this quiz")
        item, question = found
        if question.type != "short" and req.selected_index is not None:
            if req.selected_index >= len(question.options or []):
                raise ValidationFailed("selected_index is out of range")
        if req.selected_indexes is not None:
            if question.type != "multi":
                raise ValidationFailed("selected_indexes is for multiple-answer questions")
            if any(i >= len(question.options or []) for i in req.selected_indexes):
                raise ValidationFailed("selected_indexes is out of range")
        picked = sorted(set(req.selected_indexes)) if req.selected_indexes else None
        # Claim the item first: a second submit (even a simultaneous one) fails here.
        # If grading then fails, the request's transaction rolls this back.
        if not await self.quizzes.mark_item_answered(item.id):
            raise Conflict("This question was already answered.")

        chunk, file_name = await self._source(question)
        outcome = await self.grading.grade(
            question,
            selected_index=req.selected_index,
            selected_indexes=picked,
            answer_text=req.answer_text,
            source=chunk,
            source_label=f"file: {file_name}, page: {chunk.page_start}" if chunk else "",
        )
        await self.attempts.add(
            user_id=user_id,
            question_id=question.id,
            outcome=outcome,
            quiz_item_id=item.id,
            answer_text=req.answer_text,
            selected_index=req.selected_index,
            selected_indexes=picked,
            time_spent_sec=req.time_spent_sec,
            # The clock decides "when", so streaks and weekly changes follow it.
            answered_at=self.clock.now(),
        )
        if self.reviews is not None and is_missed(outcome.verdict):
            # Missed questions come back in review tomorrow (spec §4.7).
            await self.reviews.add_missed_question(user_id, question.id, question.course_id)
        next_item = next(
            (self._item_out(i, q) for i, q in items if i.status == "pending" and i.id != item.id),
            None,
        )
        return AnswerFeedbackOut(
            verdict=outcome.verdict,
            score=outcome.score,
            explanation=outcome.explanation,
            correct_answer=self._correct_answer(question),
            matched_points=outcome.matched_points,
            missing_points=outcome.missing_points,
            citation=self._citation(chunk, file_name),
            next_item=next_item,
        )

    async def finish_quiz(self, user_id: UUID, quiz_id: UUID) -> QuizFinishOut:
        """Score = average over all items; unanswered ones count as 0.
        Safe to call twice."""
        quiz = await self._load_quiz(user_id, quiz_id)
        items = await self.quizzes.items(quiz.id)
        attempts = await self.attempts.for_quiz_items([i.id for i, _ in items], user_id=user_id)
        per_item = [
            ItemScoreOut(
                item_id=item.id,
                position=item.position,
                verdict=attempts[item.id].verdict if item.id in attempts else None,
                score=attempts[item.id].score if item.id in attempts else 0.0,
            )
            for item, _ in items
        ]
        score = quiz_score([p.score for p in per_item])
        if quiz.status != "finished":
            await self.quizzes.finish(quiz.id, score, self.clock.now())
        return QuizFinishOut(
            quiz_id=quiz.id,
            score=score,
            answered=len(attempts),
            total=len(items),
            per_item=per_item,
        )

    # ---- question selection and generation --------------------------------

    @staticmethod
    def type_plan(
        count: int, types: list[str] | None, counts: dict[str, int] | None = None
    ) -> list[str]:
        """Which type each position should have, e.g. [mcq, short, short].
        With counts, the types take turns until each has its number, so they
        are spread through the quiz: {mcq: 3, multi: 1} -> mcq, multi, mcq, mcq."""
        if counts:
            left = {t: k for t, k in counts.items() if k > 0}
            plan: list[str] = []
            while left:
                for t in list(left):
                    plan.append(t)
                    left[t] -= 1
                    if not left[t]:
                        del left[t]
            return plan
        mix = list(dict.fromkeys(types)) if types else DEFAULT_MIX
        return [mix[i % len(mix)] for i in range(count)]

    async def _select_questions(
        self,
        user_id: UUID,
        chunks: list[Chunk],
        plan: list[str],
        unseen_first: bool = False,
        prefer_difficulty: str | None = None,
    ) -> list[Question]:
        """Fill the plan from the bank in this student's priority order.
        Positions whose type is unavailable take any remaining allowed type."""
        # One query per type: a bank full of one type must not crowd the
        # others out of the shortlist.
        chunk_ids = [c.id for c in chunks]
        pool: list[Question] = []
        for kind, k in sorted(Counter(plan).items()):
            pool += await self.questions.candidates_for_chunks(
                chunk_ids,
                user_id,
                [kind],
                limit=k * 4,
                unseen_first=unseen_first,
                prefer_difficulty=prefer_difficulty,
            )
        chosen: list[Question] = []
        for wanted in plan:
            pick = next((q for q in pool if q.type == wanted and q not in chosen), None)
            if pick is not None:
                chosen.append(pick)
        leftovers = [q for q in pool if q not in chosen]
        chosen += leftovers[: len(plan) - len(chosen)]
        return chosen

    @staticmethod
    def _missing_types(plan: list[str], selected: list[Question]) -> Counter:
        missing = Counter(plan)
        missing.subtract(Counter(q.type for q in selected))
        return +missing  # keep positive counts only

    @staticmethod
    def _generation_counts(missing: Counter) -> dict[str, int]:
        """What to generate: what is missing, topped up to MIN_GENERATE (a few
        spares for the bank) and capped at MAX_GENERATE. Spares go to the
        missing types in turn."""
        counts = dict(sorted(missing.items()))
        kinds = list(counts)
        i = 0
        while sum(counts.values()) < MIN_GENERATE:
            counts[kinds[i % len(kinds)]] += 1
            i += 1
        while sum(counts.values()) > MAX_GENERATE:
            biggest = max(counts, key=counts.get)
            counts[biggest] -= 1
        return counts

    async def _ensure_supply(
        self, material: Material, chunks: list[Chunk], missing: Counter
    ) -> bool:
        """Generate the missing questions and save them to the shared bank.

        The slides are cut into windows that fit one AI call. The questions
        are dealt out over the windows, least-covered first, so the whole file
        gets asked about (not just its first slides) and repeat quizzes move
        on to new parts. Windows run in parallel, a few at a time; batches
        within one window run in turn, so they can avoid each other's questions.
        Returns whether any AI call failed (after retries)."""
        wanted = [t for t, k in self._generation_counts(missing).items() for _ in range(k)]
        windows = slide_windows(chunks, len(wanted))
        coverage = [await self.questions.existing_texts([c.id for c in w]) for w in windows]
        order = sorted(range(len(windows)), key=lambda i: len(coverage[i]))  # stable
        jobs = {i: wanted[n :: len(order)] for n, i in enumerate(order)}
        gate = asyncio.Semaphore(GENERATION_CONCURRENCY)

        async def run(i: int) -> list[QuestionDraft]:
            sources = [ScoredChunk(chunk=c, file_name=material.file_name) for c in windows[i]]
            existing, drafts = list(coverage[i]), []
            still = Counter(jobs[i])
            # The model sometimes writes fewer than asked, or ones that fail
            # checks: ask again for what is still missing, a bounded number of
            # times, and stop when a call adds nothing new.
            for _ in range(-(-len(jobs[i]) // MAX_PER_CALL) + EXTRA_CALLS):
                if not +still:
                    break
                counts = dict(_take(still, MAX_PER_CALL))
                batch = await self._generate(gate, sources, counts, existing)
                if not batch:
                    break  # this part of the slides has nothing more to ask about
                drafts += batch
                existing += [d.question for d in batch]
                still.subtract(Counter(d.type for d in batch))
            return drafts

        results = await asyncio.gather(*(run(i) for i in jobs if jobs[i]), return_exceptions=True)
        drafts, errors, seen = [], [], set()
        for result in results:
            if isinstance(result, BaseException):
                errors.append(result)
                continue
            for draft in result:  # parallel windows can still write the same question
                key = draft.question.strip().lower()
                if key not in seen:
                    seen.add(key)
                    drafts.append(draft)
        if drafts:
            await self.questions.insert_many(material.course_id, drafts)
        elif errors:
            raise errors[0]
        return bool(errors)

    async def _generate(
        self,
        gate: asyncio.Semaphore,
        sources: list[ScoredChunk],
        counts: dict[str, int],
        existing: list[str],
    ) -> list[QuestionDraft]:
        """One AI call; when the AI is busy (it often is, for a few seconds),
        wait and ask again. The wait does not hold a place in the gate."""
        for delay in (*RETRY_DELAYS, None):
            try:
                async with gate:
                    return await self.generator.generate(sources, counts, existing)
            except AIUnavailable:
                if delay is None:
                    raise
                await asyncio.sleep(delay)
        raise AssertionError("unreachable")

    # ---- helpers ----------------------------------------------------------

    async def _load_material(self, user_id: UUID, material_id: UUID) -> Material:
        material = await self.materials.get(material_id)
        if material is None:
            raise NotFound("Material not found")
        await self.access.get_access(user_id, material.course_id)
        return material

    async def _load_quiz(self, user_id: UUID, quiz_id: UUID):
        quiz = await self.quizzes.get(quiz_id, user_id=user_id)
        if quiz is None:
            raise NotFound("Quiz not found")
        return quiz

    async def _source(self, question: Question) -> tuple[Chunk | None, str]:
        if question.chunk_id is None:
            return None, ""
        chunk = await self.chunks.get(question.chunk_id)
        if chunk is None:
            return None, ""
        material = await self.materials.get(chunk.material_id)
        return chunk, material.file_name if material else ""

    def _citation(self, chunk: Chunk | None, file_name: str) -> CitationOut | None:
        if chunk is None:
            return None
        c = self.citations.for_chunk(chunk, file_name)
        return CitationOut(**c.__dict__)

    async def _item_result(self, question: Question, attempt: Attempt | None) -> ItemResultOut:
        """The result of an answer; without one (the quiz ended first), the
        right answer with a score of 0."""
        chunk, file_name = await self._source(question)
        selected = attempt.selected_index if attempt else None
        ticked = attempt.selected_indexes if attempt else None
        your_answer = attempt.answer_text if attempt else None
        if selected is not None and question.options:
            your_answer = question.options[selected]
        if ticked and question.options:
            your_answer = "; ".join(question.options[i] for i in ticked)
        return ItemResultOut(
            verdict=attempt.verdict if attempt else "wrong",
            score=attempt.score if attempt else 0.0,
            explanation=attempt.explanation if attempt else "",
            correct_answer=self._correct_answer(question),
            your_answer=your_answer,
            citation=self._citation(chunk, file_name),
            selected_index=selected,
            correct_index=question.correct_index if question.options else None,
            selected_indexes=ticked if question.type == "multi" else None,
            correct_indexes=question.correct_indexes if question.type == "multi" else None,
            answered=attempt is not None,
        )

    @staticmethod
    def _correct_answer(question: Question) -> str:
        if question.options and question.correct_indexes:
            return "; ".join(question.options[i] for i in question.correct_indexes)
        if question.options and question.correct_index is not None:
            return question.options[question.correct_index]
        return question.reference_answer

    @staticmethod
    def _item_out(
        item: QuizItem, question: Question, result: ItemResultOut | None = None
    ) -> QuizItemOut:
        return QuizItemOut(
            id=item.id,
            position=item.position,
            type=question.type,
            question=question.question,
            options=question.options,
            status="answered" if result else item.status,
            result=result,
        )


def _take(counts: Counter, limit: int) -> Counter:
    """Up to limit items from counts (positive ones only), types in turn."""
    taken: Counter = Counter()
    left = +counts
    while sum(taken.values()) < limit and +left:
        for kind in sorted(+left):
            if sum(taken.values()) < limit and left[kind] > 0:
                taken[kind] += 1
                left[kind] -= 1
    return taken


def slide_windows(chunks: list[Chunk], questions: int = 0) -> list[list[Chunk]]:
    """Consecutive slides, each group within one AI call's text budget.
    A big quiz on a small file gets smaller groups too (about one per
    MAX_PER_CALL questions): each call then focuses on its own slides, so
    the questions repeat less, and the groups run in parallel."""
    total = sum(c.token_count for c in chunks)
    wanted = min(len(chunks), -(-questions // MAX_PER_CALL))
    budget = (
        min(GENERATION_TOKEN_BUDGET, -(-total // wanted))
        if wanted > 1
        else (GENERATION_TOKEN_BUDGET)
    )
    windows: list[list[Chunk]] = [[]]
    used = 0
    for chunk in chunks:
        if windows[-1] and used + chunk.token_count > budget:
            windows.append([])
            used = 0
        windows[-1].append(chunk)
        used += chunk.token_count
    return windows if windows[0] else []
