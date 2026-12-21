"""QuizService (L3): "Quiz me on these slides", answer, finish.

A quiz covers one file (optionally a page range) or several files of a
course. With several files the questions are shared out evenly and mixed.
Questions come from the shared bank first (previously wrong, then unseen, then
the rest); missing ones are generated with P5 and saved to the bank for the
whole class.
"""

from collections import Counter
from uuid import UUID

from app.ai.generators.question_generator import QuestionGenerator
from app.ai.rag.citations import CitationBuilder
from app.core.clock import Clock
from app.core.errors import AIUnavailable, Conflict, NotFound, ValidationFailed
from app.core.types import ScoredChunk
from app.db.models import Attempt, Chunk, Material, Question, QuizItem
from app.domain.scoring import quiz_score
from app.repositories.attempt_repo import AttemptRepository
from app.repositories.chunk_repo import ChunkRepository
from app.repositories.material_repo import MaterialRepository
from app.repositories.question_repo import QuestionRepository
from app.repositories.quiz_repo import QuizRepository
from app.schemas.common import CitationOut
from app.schemas.quiz import (
    AnswerFeedbackOut,
    AnswerSubmit,
    ItemResultOut,
    ItemScoreOut,
    QuizCreate,
    QuizFinishOut,
    QuizItemOut,
    QuizOut,
)
from app.services.access_service import AccessService
from app.services.grading_service import GradingService

# Spec default: 1 multiple-choice + 2 short answers; longer quizzes repeat it.
DEFAULT_MIX = ["mcq", "short", "short"]
MIN_GENERATE = 3
MAX_GENERATE = 10
GENERATION_TOKEN_BUDGET = 6000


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
    ):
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

    async def create_quiz(self, user_id: UUID, req: QuizCreate) -> QuizOut:
        materials = [await self._load_material(user_id, mid) for mid in req.material_ids]
        if len({m.course_id for m in materials}) > 1:
            raise ValidationFailed("All files must be from the same course.")
        busy = [m.file_name for m in materials if m.status != "ready"]
        if busy:
            raise Conflict(f"{', '.join(busy)} is still being processed. Try again in a moment.")

        plan = self._type_plan(req.count, req.types)
        shares = self._share_plan(plan, len(materials))
        picked: list[list[Question]] = []
        for material, share in zip(materials, shares, strict=True):
            chunks = await self.chunks.list_for_range(material.id, req.page_from, req.page_to)
            if not chunks:
                if len(materials) == 1:
                    raise ValidationFailed("There are no slides with text in that range.")
                continue  # a file with no text: the others still make a quiz
            picked.append(await self._questions_for(user_id, material, chunks, share))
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
        )
        return await self.get_quiz(user_id, quiz.id)

    async def _questions_for(
        self, user_id: UUID, material: Material, chunks: list[Chunk], plan: list[str]
    ) -> list[Question]:
        """One file's share: from the bank, generating what is missing."""
        selected = await self._select_questions(user_id, chunks, plan)
        missing = self._missing_types(plan, selected)
        if missing:
            await self._ensure_supply(material, chunks, missing)
            selected = await self._select_questions(user_id, chunks, plan)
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
            result = await self._item_result(question, attempt) if attempt else None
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
        )

    async def submit_answer(
        self, user_id: UUID, quiz_id: UUID, req: AnswerSubmit
    ) -> AnswerFeedbackOut:
        """Verify the item, grade it, store the attempt, return feedback with
        the source slide and the next question."""
        quiz = await self._load_quiz(user_id, quiz_id)
        if quiz.status == "finished":
            raise Conflict("This quiz is already finished.")
        items = await self.quizzes.items(quiz.id)
        found = next(((i, q) for i, q in items if i.id == req.quiz_item_id), None)
        if found is None:
            raise NotFound("Question not found in this quiz")
        item, question = found
        if question.type != "short" and req.selected_index is not None:
            if req.selected_index >= len(question.options or []):
                raise ValidationFailed("selected_index is out of range")
        # Claim the item first: a second submit (even a simultaneous one) fails here.
        # If grading then fails, the request's transaction rolls this back.
        if not await self.quizzes.mark_item_answered(item.id):
            raise Conflict("This question was already answered.")

        chunk, file_name = await self._source(question)
        outcome = await self.grading.grade(
            question,
            selected_index=req.selected_index,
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
            time_spent_sec=req.time_spent_sec,
        )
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
    def _type_plan(count: int, types: list[str] | None) -> list[str]:
        """Which type each position should have, e.g. [mcq, short, short]."""
        mix = list(dict.fromkeys(types)) if types else DEFAULT_MIX
        return [mix[i % len(mix)] for i in range(count)]

    async def _select_questions(
        self, user_id: UUID, chunks: list[Chunk], plan: list[str]
    ) -> list[Question]:
        """Fill the plan from the bank in this student's priority order.
        Positions whose type is unavailable take any remaining allowed type."""
        pool = await self.questions.candidates_for_chunks(
            [c.id for c in chunks], user_id, sorted(set(plan)), limit=len(plan) * 4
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
    ) -> None:
        """Generate the missing questions and save them to the shared bank."""
        sources, used = [], 0
        for chunk in chunks:  # in slide order, within the prompt budget
            if sources and used + chunk.token_count > GENERATION_TOKEN_BUDGET:
                break
            sources.append(ScoredChunk(chunk=chunk, file_name=material.file_name))
            used += chunk.token_count
        existing = await self.questions.existing_texts([c.id for c in chunks])
        drafts = await self.generator.generate(sources, self._generation_counts(missing), existing)
        if drafts:
            await self.questions.insert_many(material.course_id, drafts)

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

    async def _item_result(self, question: Question, attempt: Attempt) -> ItemResultOut:
        chunk, file_name = await self._source(question)
        your_answer = attempt.answer_text
        if attempt.selected_index is not None and question.options:
            your_answer = question.options[attempt.selected_index]
        return ItemResultOut(
            verdict=attempt.verdict,
            score=attempt.score,
            explanation=attempt.explanation,
            correct_answer=self._correct_answer(question),
            your_answer=your_answer,
            citation=self._citation(chunk, file_name),
        )

    @staticmethod
    def _correct_answer(question: Question) -> str:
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
