"""PastPaperReader: owns prompt P11. The AI looks at an old exam's pages and
says what the exam is like: its choice questions (each becomes a "slot" that
new questions imitate), the time allowed, and how the examiner asks.

The AI's reading is checked here: odd values are dropped, not trusted."""

import base64
from dataclasses import dataclass, field
from uuid import UUID

from app.ai.guards import clamp_text, wrap_untrusted
from app.ai.llm import LLMClient
from app.ai.prompt_registry import PromptRegistry
from app.ai.schemas import PaperQuestionLLM, PastPaperLLM
from app.ingestion.paper_files import PDF, PaperFile, text_layer

PROMPT = "p11_past_paper"
MAX_SLOTS = 100
MAX_OPTIONS = 6
MAX_STYLE_NOTES = 6


@dataclass(frozen=True)
class PaperReading:
    title: str | None
    duration_minutes: int | None
    total_marks: float | None
    style: list[str]
    other_questions: int
    # One dict per choice question, as stored in past_papers.questions.
    slots: list[dict] = field(default_factory=list)
    model: str = ""
    prompt_version: str = ""


class PastPaperReader:
    def __init__(self, llm: LLMClient, prompts: PromptRegistry):
        self.llm = llm
        self.prompts = prompts

    async def read(self, files: list[PaperFile], *, course_id: UUID | None = None) -> PaperReading:
        text = text_layer(files)
        messages, version = self.prompts.render(
            PROMPT,
            text_layer=(
                "The text printed on them, for exact wording:\n"
                + wrap_untrusted("PAPER_TEXT", text)
                if text
                else "They are photos or a scan: read the text from the pages."
            ),
        )
        # The pages go after the instructions, as files the model looks at.
        messages[-1]["content"] = [
            {"type": "text", "text": messages[-1]["content"]},
            *(_part(f) for f in files),
        ]
        reply = await self.llm.generate_structured(
            "pages",
            PastPaperLLM,
            messages,
            prompt_version=version,
            feature="paper",
            course_id=course_id,
        )
        slots = [s for s in (_slot(q) for q in reply.questions) if s is not None]
        return PaperReading(
            title=clamp_text(reply.title.strip(), 200) or None,
            duration_minutes=(
                reply.duration_minutes
                if reply.duration_minutes and 1 <= reply.duration_minutes <= 600
                else None
            ),
            total_marks=reply.total_marks if reply.total_marks and reply.total_marks > 0 else None,
            style=[clamp_text(s.strip(), 200) for s in reply.style if s.strip()][:MAX_STYLE_NOTES],
            other_questions=max(0, min(reply.other_questions, 1000)),
            slots=slots[:MAX_SLOTS],
            model=self.llm.model_for("pages"),
            prompt_version=version,
        )


def _part(f: PaperFile) -> dict:
    """A page as a LangChain content block: a PDF as a file, a photo as an image."""
    return {
        "type": "file" if f.mime == PDF else "image",
        "base64": base64.b64encode(f.content).decode(),
        "mime_type": f.mime,
    }


def _slot(q: PaperQuestionLLM) -> dict | None:
    question = clamp_text(" ".join(q.question.split()), 2000)
    if not question:
        return None
    options = [clamp_text(" ".join(o.split()), 500) for o in q.options if o.strip()]
    if q.type == "true_false":
        options = []
    elif len(options) < 2:
        options = []  # unread options: new questions get the usual 4
    return {
        "number": clamp_text(q.number.strip(), 20),
        "type": q.type,
        "question": question,
        "options": options[:MAX_OPTIONS],
        "marks": q.marks if q.marks and 0 < q.marks <= 1000 else None,
        "idea": clamp_text(" ".join(q.idea.split()), 200) or clamp_text(question, 120),
        "pattern": clamp_text(" ".join(q.pattern.split()), 300),
        "missing": False,
    }
