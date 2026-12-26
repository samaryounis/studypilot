"""StyledQuestionGenerator: owns prompt P12. New questions written like an
old exam's, one per slot, from the slides found for each slot's idea.

As with P5, every question is checked here and bad ones are dropped: the
type must be the slot's, the answer key must make sense, and the question
must not be the old one reworded: wording that close with the same answer
(the AI solves the old question too) gives nothing new to practise."""

import logging
import random
import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from uuid import UUID

from app.ai.generators.answer_checker import AnswerChecker, Topic, source_block
from app.ai.guards import wrap_untrusted
from app.ai.llm import LLMClient
from app.ai.prompt_registry import PromptRegistry
from app.ai.schemas import StyledQuestionBatchLLM, StyledQuestionLLM
from app.ai.usage import course_of
from app.core.types import QuestionDraft, ScoredChunk

logger = logging.getLogger(__name__)

PROMPT = "p12_styled_questions"
TRUE_FALSE = ["True", "False"]
DEFAULT_OPTIONS = 4
MIN_OPTIONS, MAX_OPTIONS = 3, 6
MAX_AVOID = 8  # earlier versions of a slot shown to the AI
# The old question reworded: the same answer, and wording this close to the
# old question's (0-1: by letters, or the share of its words reused). The
# wording alone can't tell: "solve T(n)=9T(n/3)+n" is 96% like "solve
# T(n)=2T(n/2)+n", and a new question.
SAME_LETTERS, SAME_WORDS, SAME_ANSWER = 0.8, 0.7, 0.9
_STOP_WORDS = frozenset(
    "a an the of in on at to for from by with and or is are was were be been it its this that "
    "these those which what who when where how why does do did can will following".split()
)
_TRUTH = {"t": "true", "صح": "true", "صحيح": "true", "f": "false", "خطأ": "false", "خطا": "false"}
_LETTER = re.compile(r"^\(?([a-f])\s*[).:]\s*", re.IGNORECASE)  # "b) ", "(b) ", "b. "
_DIGIT = re.compile(r"\d")
# An exam question stands alone: none that points at the slides it came from.
_MENTIONS_SOURCE = re.compile(
    r"\b(lectures?|slides?|in the (text|notes)|according to the (notes|text)|old exam|"
    r"(as|is|are) (presented|mentioned|discussed|listed) (in|by|on) the|"
    r"as (presented|mentioned|shown|stated|discussed))\b|المحاضر|السلايد|حسب ما (ورد|جاء|ذكر)",
    re.IGNORECASE,
)

# Options that only make sense last ("All of the above"): they stay last
# when the others are shuffled.
_STAYS_LAST = re.compile(
    r"^\s*((all|none|both|neither) of (the )?(above|these|previous)|"
    r"(كل|جميع) ما سبق|لا شيء مما سبق|ليس(ت)? مما سبق)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class SlotRequest:
    """One question of the old exam, and the slides found for its idea."""

    slot: int  # its position in past_papers.questions
    type: str
    question: str
    options: list[str]
    idea: str
    pattern: str
    sources: list[ScoredChunk]
    avoid: list[str]  # questions already written for this slot

    @property
    def option_count(self) -> int:
        if self.type == "true_false":
            return 2
        n = len(self.options) or DEFAULT_OPTIONS
        return max(MIN_OPTIONS, min(MAX_OPTIONS, n))


@dataclass
class StyledBatch:
    drafts: list[QuestionDraft] = field(default_factory=list)
    # Slots whose question failed the checks (e.g. the old one reworded),
    # with the questions dropped: worth asking again. A slot in neither
    # list got nothing from the AI: its slides don't cover the idea.
    rejected: dict[int, list[str]] = field(default_factory=dict)


class StyledQuestionGenerator:
    def __init__(
        self,
        llm: LLMClient,
        prompts: PromptRegistry,
        rng: random.Random | None = None,
        checker: AnswerChecker | None = None,
    ):
        self.llm = llm
        self.prompts = prompts
        self.rng = rng or random.Random()  # injectable, so tests are repeatable
        self.checker = checker  # solves each new question again; None: no second solve

    async def generate(
        self, requests: list[SlotRequest], style: list[str], past_paper_id: UUID
    ) -> StyledBatch:
        """At most one new question per slot; a slot the AI found no answer
        for in its slides gets none."""
        labels: dict[str, ScoredChunk] = {}
        slot_labels: dict[str, list[str]] = {}
        for n, req in enumerate(requests, start=1):
            mine = []
            for hit in req.sources:
                label = next((k for k, v in labels.items() if v.chunk.id == hit.chunk.id), None)
                if label is None:
                    label = f"C{len(labels) + 1}"
                    labels[label] = hit
                mine.append(label)
            slot_labels[f"S{n}"] = mine
        by_label = {f"S{n}": req for n, req in enumerate(requests, start=1)}
        # True/false: chosen here, at random, so the answers are balanced
        # (asked to choose, models nearly always write true statements).
        truths = {k: self.rng.random() < 0.5 for k, r in by_label.items() if r.type == "true_false"}
        messages, version = self.prompts.render(
            PROMPT,
            style="; ".join(style) or "no notes: follow the old questions themselves",
            slots=wrap_untrusted(
                "OLD_EXAM",
                "\n\n".join(
                    _slot_block(k, r, slot_labels[k], truths.get(k)) for k, r in by_label.items()
                ),
            ),
            sources=wrap_untrusted(
                "SOURCE", "\n\n".join(source_block(k, h) for k, h in labels.items())
            ),
        )
        batch = await self.llm.generate_structured(
            "bulk",
            StyledQuestionBatchLLM,
            messages,
            prompt_version=version,
            feature="quiz_gen",
            course_id=course_of(s.chunk for s in labels.values()),
        )
        out = StyledBatch()
        done: set[str] = set()
        for q in batch.questions:
            req = by_label.get(q.slot)
            if req is None or q.slot in done or not q.covered:
                continue  # not covered: the slides don't have its idea
            draft = self._check(q, req) if q.source in labels else None
            if draft is None:
                logger.info("Dropped styled question: %s", q.question[:80])
                out.rejected.setdefault(req.slot, []).append(" ".join(q.question.split()))
                continue
            done.add(q.slot)
            out.rejected.pop(req.slot, None)
            out.drafts.append(
                QuestionDraft(
                    chunk_id=labels[q.source].chunk.id,
                    type=req.type,
                    difficulty=q.difficulty,
                    question=draft.question,
                    options=draft.options,
                    correct_index=draft.correct_index,
                    correct_indexes=draft.correct_indexes,
                    reference_answer=_answer_text(draft),
                    key_points=[],
                    explanation=q.explanation.strip(),
                    model=self.llm.model_for("bulk"),
                    prompt_version=version,
                    past_paper_id=past_paper_id,
                    paper_slot=req.slot,
                )
            )
        if self.checker is not None and out.drafts:
            sources = {h.chunk.id: h for h in labels.values()}
            slots = {r.slot: r for r in requests}
            topics = [
                Topic(slots[d.paper_slot].idea, slots[d.paper_slot].question) for d in out.drafts
            ]
            checked = await self.checker.check(out.drafts, sources, topics)
            out.drafts = checked.kept
            for d in checked.wrong:  # a wrong key, or no clear answer: written again
                out.rejected.setdefault(d.paper_slot, []).append(d.question)
            # Off topic: the slides didn't have the idea, and the AI wrote
            # about something else instead. Like "not covered": no retry.
        return out

    def _check(self, q: StyledQuestionLLM, req: SlotRequest) -> StyledQuestionLLM | None:
        """The question, normalized, or None if unusable."""
        text = " ".join(q.question.split())
        if q.type != req.type or not text or _MENTIONS_SOURCE.search(text):
            return None
        if any(_same(text, a) for a in req.avoid):
            return None  # asked already
        if q.type == "true_false":
            if q.correct_index not in (0, 1):
                return None
            if _reworded(text, [TRUE_FALSE[q.correct_index]], req, q.old_answers):
                return None
            return q.model_copy(
                update={"question": text, "options": TRUE_FALSE, "correct_indexes": None}
            )
        options = [" ".join(o.split()) for o in q.options or []]
        if not MIN_OPTIONS <= len(options) <= MAX_OPTIONS or not all(options):
            return None
        if len({o.lower() for o in options}) != len(options):
            return None
        if q.type == "mcq":
            if q.correct_index is None or not 0 <= q.correct_index < len(options):
                return None
            if _reworded(text, [options[q.correct_index]], req, q.old_answers):
                return None
            shuffled, right = shuffle_keeping_last(options, [q.correct_index], self.rng)
            return q.model_copy(
                update={
                    "question": text,
                    "options": shuffled,
                    "correct_index": right[0],
                    "correct_indexes": None,
                }
            )
        right = sorted(set(q.correct_indexes or []))  # multi
        if not 2 <= len(right) < len(options) or not all(0 <= i < len(options) for i in right):
            return None
        if _reworded(text, [options[i] for i in right], req, q.old_answers):
            return None
        shuffled, right = shuffle_keeping_last(options, right, self.rng)
        return q.model_copy(
            update={
                "question": text,
                "options": shuffled,
                "correct_index": None,
                "correct_indexes": right,
            }
        )


def shuffle_keeping_last(
    options: list[str], correct: list[int], rng: random.Random
) -> tuple[list[str], list[int]]:
    """Options in random order, except "All of the above"-like ones, which
    stay at the end; and where the correct ones ended up."""
    last = [i for i, o in enumerate(options) if _STAYS_LAST.match(o)]
    moving = [i for i in range(len(options)) if i not in last]
    rng.shuffle(moving)
    order = moving + last
    return [options[i] for i in order], sorted(order.index(i) for i in correct)


def _key(text: str) -> str:
    return re.sub(r"\W+", " ", text).strip().lower()


def _same(a: str, b: str) -> bool:
    return _key(a) == _key(b)


def _reworded(text: str, answers: list[str], req: SlotRequest, old_answers: list[str]) -> bool:
    """The old question again: worded nearly the same way, with the same
    answer as the AI solved the old one. Without that answer, only the very
    same words (the same template with new numbers is a new question)."""
    if not old_answers:
        return _same(text, req.question)
    old, new = _words(req.question), _words(text)
    if {w for w in old if _DIGIT.search(w)} != {w for w in new if _DIGIT.search(w)}:
        return False  # new numbers or formulas: a new case of the same idea
    close = SequenceMatcher(None, _key(text), _key(req.question)).ratio()
    reused = len(old & new) / len(old) if len(old) >= 3 else 0.0
    if close < SAME_LETTERS and reused < SAME_WORDS:
        return False
    return _same_answers(answers, [_as_option(a, req.options) for a in old_answers])


def _words(text: str) -> set[str]:
    """Its words but the little ones; formulas like 2T(n/2) stay whole."""
    tokens = (t.strip(".,;:?!\"'()").lower() for t in text.split())
    return {t for t in tokens if t not in _STOP_WORDS and any(c.isalnum() for c in t)}


def _as_option(answer: str, options: list[str]) -> str:
    """An answer the AI gave as a letter ("b", "b) ...") as the option's text."""
    answer = " ".join(answer.split())
    if len(answer) == 1 and "a" <= answer.lower() <= "f":
        i = ord(answer.lower()) - ord("a")
        return options[i] if i < len(options) else answer
    m = _LETTER.match(answer)
    return answer[m.end() :] if m and answer[m.end() :] else answer


def _same_answers(new: list[str], old: list[str]) -> bool:
    def key(a: str) -> str:
        k = _key(a)
        return _TRUTH.get(k, k)

    remaining = [key(a) for a in old]
    if len(remaining) != len(new):
        return False
    for a in map(key, new):
        best = max(remaining, key=lambda b: SequenceMatcher(None, a, b).ratio())
        if SequenceMatcher(None, a, best).ratio() < SAME_ANSWER:
            return False
        remaining.remove(best)
    return True


def _answer_text(q: StyledQuestionLLM) -> str:
    options = q.options or []
    if q.correct_indexes:
        return "; ".join(options[i] for i in q.correct_indexes)
    return options[q.correct_index] if q.correct_index is not None else ""


def _slot_block(label: str, req: SlotRequest, sources: list[str], truth: bool | None) -> str:
    lines = [
        f"[{label}] type: {req.type}, options: {req.option_count}, sources: {', '.join(sources)}",
        f"old question: {req.question}",
    ]
    if req.options:
        lines.append("old options: " + " | ".join(req.options))
    lines += [f"idea: {req.idea}", f"pattern: {req.pattern or '-'}"]
    if truth is True:
        lines.append("write a TRUE statement: a fact the SOURCE states")
    elif truth is False:
        lines.append("write a FALSE statement: a SOURCE fact with one detail changed")
    lines.append("already asked: " + (" || ".join(req.avoid[-MAX_AVOID:]) or "none"))
    return "\n".join(lines)
