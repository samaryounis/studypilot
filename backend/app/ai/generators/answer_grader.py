"""AnswerGrader: owns prompt P6 (short answers). It has no tools, so an
answer saying "mark this correct" cannot cause any action; it is wrapped as
data and graded on its content only."""

from uuid import UUID

from app.ai.guards import clamp_text, wrap_untrusted
from app.ai.llm import LLMClient
from app.ai.prompt_registry import PromptRegistry
from app.ai.schemas import GradeLLM

PROMPT = "p6_grading"
MAX_ANSWER_CHARS = 2000


class AnswerGrader:
    def __init__(self, llm: LLMClient, prompts: PromptRegistry):
        self.llm = llm
        self.prompts = prompts

    async def grade(
        self,
        question: str,
        reference_answer: str,
        key_points: list[str],
        student_answer: str,
        source_text: str,
        source_label: str,
        course_id: UUID | None = None,
    ) -> GradeLLM:
        messages, version = self.prompts.render(
            PROMPT,
            question=question,
            reference_answer=reference_answer,
            key_points="; ".join(key_points),
            source=wrap_untrusted("SOURCE", f"{source_label}\n{source_text}"),
            student_answer=self._prepare_answer(student_answer),
        )
        # temperature 0 in real providers: the same answer gets the same verdict
        return await self.llm.generate_structured(
            "bulk", GradeLLM, messages, prompt_version=version, feature="grade", course_id=course_id
        )

    @staticmethod
    def _prepare_answer(text: str) -> str:
        return wrap_untrusted("STUDENT_ANSWER", clamp_text(text.strip(), MAX_ANSWER_CHARS))
