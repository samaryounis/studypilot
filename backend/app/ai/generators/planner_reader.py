"""PlannerReader: owns prompt P10. Reads a chat message that looks like a
planner request and returns what it asks for, with dates already worked out
in the student's own calendar. It creates nothing itself."""

from datetime import datetime

from app.ai.guards import clamp_text, wrap_untrusted
from app.ai.llm import LLMClient
from app.ai.prompt_registry import PromptRegistry
from app.ai.schemas import PlannerIntentLLM

PROMPT = "p10_planner"
MESSAGE_CHARS = 1000


class PlannerReader:
    def __init__(self, llm: LLMClient, prompts: PromptRegistry):
        self.llm = llm
        self.prompts = prompts

    async def read(
        self, message: str, local_now: datetime, timezone: str, courses: list[str]
    ) -> PlannerIntentLLM:
        """Raises AIUnavailable when the AI is busy."""
        messages, version = self.prompts.render(
            PROMPT,
            weekday=local_now.strftime("%A"),
            today=local_now.date().isoformat(),
            now_time=local_now.strftime("%H:%M"),
            timezone=timezone,
            courses="; ".join(courses) or "(none)",
            message=wrap_untrusted("MESSAGE", clamp_text(message, MESSAGE_CHARS)),
        )
        intent = await self.llm.generate_structured(
            "chat", PlannerIntentLLM, messages, prompt_version=version, feature="planner"
        )
        intent.items = intent.items[:5]
        return intent
