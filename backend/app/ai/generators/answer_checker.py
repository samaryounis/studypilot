"""AnswerChecker: owns prompt P13. A second, independent solve of new
questions: the AI answers each one without its key, and a question whose
key it doesn't reach is dropped.

Worth the extra call where a wrong key teaches the wrong thing: questions
in an old exam's style are often worked problems (apply the master theorem,
trace an algorithm), where one slip in the writer's working gives a wrong
key, and a student who answers right is marked wrong."""

import logging
from dataclasses import dataclass, field
from uuid import UUID

from app.ai.guards import wrap_untrusted
from app.ai.llm import LLMClient
from app.ai.prompt_registry import PromptRegistry
from app.ai.schemas import AnswerCheckBatchLLM
from app.ai.usage import course_of
from app.core.types import QuestionDraft, ScoredChunk

logger = logging.getLogger(__name__)

PROMPT = "p13_check_answers"
KIND = {
    "mcq": "one correct option",
    "true_false": "true or false",
    "multi": "choose all that apply",
}


@dataclass(frozen=True)
class Topic:
    """What a question was written to practise: an old exam question's idea."""

    idea: str
    old_question: str


@dataclass
class Checked:
    kept: list[QuestionDraft] = field(default_factory=list)
    wrong: list[QuestionDraft] = field(default_factory=list)  # no clear, matching answer
    off_topic: list[QuestionDraft] = field(default_factory=list)


class AnswerChecker:
    def __init__(self, llm: LLMClient, prompts: PromptRegistry):
        self.llm = llm
        self.prompts = prompts

    async def check(
        self,
        drafts: list[QuestionDraft],
        sources: dict[UUID, ScoredChunk],
        topics: list[Topic | None] | None = None,
    ) -> Checked:
        """A question is kept when the AI, solving it afresh, picks exactly
        its correct options, finds it sound and (given its topic) on topic."""
        if not drafts:
            return Checked()
        topics = topics or [None] * len(drafts)
        labels: dict[UUID, str] = {}
        for d in drafts:
            labels.setdefault(d.chunk_id, f"C{len(labels) + 1}")
        messages, version = self.prompts.render(
            PROMPT,
            questions=wrap_untrusted(
                "QUESTIONS",
                "\n\n".join(
                    _question_block(f"Q{n}", d, labels[d.chunk_id], topic)
                    for n, (d, topic) in enumerate(zip(drafts, topics, strict=True), start=1)
                ),
            ),
            sources=wrap_untrusted(
                "SOURCE",
                "\n\n".join(
                    source_block(label, sources[chunk_id]) for chunk_id, label in labels.items()
                ),
            ),
        )
        result = await self.llm.generate_structured(
            "bulk",
            AnswerCheckBatchLLM,
            messages,
            prompt_version=version,
            feature="quiz_gen",
            course_id=course_of(s.chunk for s in sources.values()),
        )
        found = {c.id.strip(): c for c in result.checks}
        out = Checked()
        for n, (d, topic) in enumerate(zip(drafts, topics, strict=True), start=1):
            c = found.get(f"Q{n}")
            if c is not None and topic is not None and not c.on_topic:
                logger.info("Off topic: %s", d.question[:80])
                out.off_topic.append(d)
            elif c is not None and c.sound and set(c.answer_indexes) == set(correct_of(d)):
                out.kept.append(d)
            else:
                logger.info("Answer check disagreed: %s", d.question[:80])
                out.wrong.append(d)
        return out


def correct_of(d: QuestionDraft) -> list[int]:
    if d.correct_indexes:
        return list(d.correct_indexes)
    return [d.correct_index] if d.correct_index is not None else []


def source_block(label: str, hit: ScoredChunk) -> str:
    c = hit.chunk
    pages = str(c.page_start) if c.page_start == c.page_end else f"{c.page_start}-{c.page_end}"
    title = c.title or c.section_title or "-"
    return f"[{label}] file: {hit.file_name}, page: {pages}, title: {title}\n{c.text}"


def _question_block(label: str, d: QuestionDraft, source: str, topic: Topic | None) -> str:
    lines = [f"[{label}] {KIND[d.type]}, source: {source}"]
    if topic is not None:
        lines.append(f"topic: {topic.idea} (the old question: {topic.old_question})")
    options = "\n".join(f"{i}. {o}" for i, o in enumerate(d.options or []))
    lines += [f"question: {d.question}", f"options:\n{options}"]
    return "\n".join(lines)
