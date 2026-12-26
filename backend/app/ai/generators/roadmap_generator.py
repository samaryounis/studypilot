"""RoadmapGenerator: owns prompt P4. Asks the AI to split one file into
topics from its outline, then repairs the answer (app.domain.roadmap) so the
topics are always in order, never overlap, and cover every content slide."""

from dataclasses import dataclass
from uuid import UUID

from app.ai.guards import clamp_text, wrap_untrusted
from app.ai.llm import LLMClient
from app.ai.prompt_registry import PromptRegistry
from app.ai.schemas import RoadmapLLM
from app.domain.roadmap import (
    SMALL_FILE,
    OutlinePage,
    TopicPlan,
    content_pages,
    repair,
    single_topic,
    topic_range,
)

PROMPT = "p4_roadmap"
TITLE_CHARS = 120
LINE_CHARS = 100


@dataclass(frozen=True)
class RoadmapDraft:
    topics: list[TopicPlan]
    model: str | None  # None when no AI call was needed
    prompt_version: str | None


def _line(p: OutlinePage) -> str:
    """p.4 | title | first line  (p.4-7 for short slides kept together)"""
    pages = f"{p.page}-{p.last}" if p.last != p.page else str(p.page)
    title = clamp_text(p.title or "-", TITLE_CHARS)
    return f"p.{pages} | {title} | {clamp_text(p.first_line, LINE_CHARS)}"


class RoadmapGenerator:
    def __init__(self, llm: LLMClient, prompts: PromptRegistry):
        self.llm = llm
        self.prompts = prompts

    async def generate(
        self,
        course_name: str,
        file_name: str,
        outline: list[OutlinePage],
        *,
        course_id: UUID | None = None,
    ) -> RoadmapDraft:
        """Raises AIUnavailable when the AI is busy (the caller retries later)."""
        content = content_pages(outline)
        if len(content) <= SMALL_FILE:
            plan = single_topic(outline, file_name)
            return RoadmapDraft([plan] if plan else [], None, None)

        low, about, high = topic_range(len(content))
        lines = "\n".join(_line(p) for p in outline)
        messages, version = self.prompts.render(
            PROMPT,
            min_topics=str(low),
            about_topics=str(about),
            max_topics=str(high),
            outline=wrap_untrusted("OUTLINE", f"Course: {course_name}\nFile: {file_name}\n{lines}"),
        )
        answer = await self.llm.generate_structured(
            "bulk",
            RoadmapLLM,
            messages,
            prompt_version=version,
            feature="roadmap",
            course_id=course_id,
        )
        plans = [
            TopicPlan(
                name=t.name,
                summary=t.summary,
                page_from=t.from_page,
                page_to=t.to_page,
                prereqs=t.prerequisite_topic_indexes,
                est_minutes=t.estimated_minutes,
            )
            for t in answer.topics
        ]
        topics = repair(plans, outline)
        if not topics:  # nothing usable: one topic for the file beats none
            plan = single_topic(outline, file_name)
            topics = [plan] if plan else []
        return RoadmapDraft(topics, self.llm.model_for("bulk"), version)
