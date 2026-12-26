"""QuestionGenerator: owns prompt P5. The LLM is imperfect, so every question
is validated here (it knows the format it asked for); bad ones are dropped."""

import logging
import random

from app.ai.guards import wrap_untrusted
from app.ai.llm import LLMClient
from app.ai.prompt_registry import PromptRegistry
from app.ai.schemas import QuestionBatchLLM, QuestionLLM
from app.ai.usage import course_of
from app.core.types import QuestionDraft, ScoredChunk

logger = logging.getLogger(__name__)

PROMPT = "p5_questions"
TRUE_FALSE = ["True", "False"]


class QuestionGenerator:
    def __init__(self, llm: LLMClient, prompts: PromptRegistry, rng: random.Random | None = None):
        self.llm = llm
        self.prompts = prompts
        # Models tend to put the right option first; we shuffle so the answer's
        # position gives nothing away. Injectable so tests are repeatable.
        self.rng = rng or random.Random()

    async def generate(
        self,
        sources: list[ScoredChunk],
        counts: dict[str, int],
        existing_questions: list[str],
    ) -> list[QuestionDraft]:
        """counts: how many of each type, e.g. {"mcq": 1, "short": 2}. Stated
        per type in the prompt: "3 questions of types mcq, short" is ambiguous."""
        n = sum(counts.values())
        types = [t for t, k in counts.items() if k > 0]
        labels = {f"C{i}": hit for i, hit in enumerate(sources, start=1)}
        blocks = "\n\n".join(self._block(label, hit) for label, hit in labels.items())
        messages, version = self.prompts.render(
            PROMPT,
            n=str(n),
            types=", ".join(f"{k} {t}" for t, k in counts.items() if k > 0),
            # The newest ones: what earlier batches for these slides just wrote.
            existing_questions="; ".join(existing_questions[-30:]) or "none",
            sources=wrap_untrusted("SOURCE", blocks),
        )
        batch = await self.llm.generate_structured(
            "bulk",
            QuestionBatchLLM,
            messages,
            prompt_version=version,
            feature="quiz_gen",
            course_id=course_of(s.chunk for s in sources),
        )
        seen = {q.strip().lower() for q in existing_questions}
        drafts: list[QuestionDraft] = []
        for q in batch.questions:
            fixed = self._validate(q, labels, set(types), seen)
            if fixed is None:
                logger.info("Dropped invalid generated question: %s", q.question[:80])
                continue
            seen.add(fixed.question.strip().lower())
            drafts.append(
                QuestionDraft(
                    chunk_id=labels[fixed.source].chunk.id,
                    type=fixed.type,
                    difficulty=fixed.difficulty,
                    question=fixed.question.strip(),
                    options=fixed.options,
                    correct_index=fixed.correct_index,
                    correct_indexes=fixed.correct_indexes,
                    reference_answer=fixed.reference_answer.strip(),
                    key_points=fixed.key_points,
                    explanation=fixed.explanation.strip(),
                    model=self.llm.model_for("bulk"),
                    prompt_version=version,
                )
            )
        return drafts[:n]

    def _validate(
        self, q: QuestionLLM, labels: dict, types: set[str], seen: set[str]
    ) -> QuestionLLM | None:
        """The question, possibly normalized, or None if unusable."""
        if q.source not in labels or q.type not in types:
            return None
        if not q.question.strip() or q.question.strip().lower() in seen:
            return None
        if q.type == "mcq":
            options = [o.strip() for o in q.options or []]
            if len(options) != 4 or len(set(options)) != 4 or not all(options):
                return None
            if q.correct_index is None or not 0 <= q.correct_index < 4:
                return None
            options, correct = shuffle_options(options, q.correct_index, self.rng)
            return q.model_copy(update={"options": options, "correct_index": correct})
        if q.type == "multi":
            options = [o.strip() for o in q.options or []]
            if len(options) != 4 or len(set(options)) != 4 or not all(options):
                return None
            right = sorted(set(q.correct_indexes or []))
            if not 2 <= len(right) <= 3 or not all(0 <= i < 4 for i in right):
                return None
            order = list(range(4))
            self.rng.shuffle(order)
            return q.model_copy(
                update={
                    "options": [options[i] for i in order],
                    "correct_indexes": sorted(order.index(i) for i in right),
                    "correct_index": None,
                }
            )
        if q.type == "true_false":
            if q.correct_index not in (0, 1):
                return None
            return q.model_copy(update={"options": TRUE_FALSE})
        # short answer: something to grade against
        key_points = [k.strip() for k in q.key_points if k.strip()]
        if not q.reference_answer.strip() or not 1 <= len(key_points) <= 6:
            return None
        return q.model_copy(
            update={"key_points": key_points, "options": None, "correct_index": None}
        )

    @staticmethod
    def _block(label: str, hit: ScoredChunk) -> str:
        c = hit.chunk
        pages = str(c.page_start) if c.page_start == c.page_end else f"{c.page_start}-{c.page_end}"
        title = c.title or c.section_title or "-"
        return f"[{label}] file: {hit.file_name}, page: {pages}, title: {title}\n{c.text}"


def shuffle_options(
    options: list[str], correct_index: int, rng: random.Random
) -> tuple[list[str], int]:
    """The same options in random order, and where the correct one ended up."""
    order = list(range(len(options)))
    rng.shuffle(order)
    return [options[i] for i in order], order.index(correct_index)
