"""LLMClient: the only door to a language model (plan §10.1).

Every call goes through generate_structured, so validation and the retry on
bad output live in one place. Providers implement one method, _complete_json.
Providers: GeminiLLM (ai/gemini.py) and the offline ExtractiveFakeLLM
(ai/fake_llm.py), chosen by LLM_PROVIDER.
"""

import logging
from abc import ABC, abstractmethod
from typing import Literal

from pydantic import BaseModel, ValidationError

from app.core.config import Settings
from app.core.errors import AIUnavailable

logger = logging.getLogger(__name__)

Role = Literal["chat", "bulk"]  # stronger model for chat, cheaper one for bulk work
Messages = list[dict[str, str]]


class LLMClient(ABC):
    model_name: str = "unknown"  # stored with generated content

    def model_for(self, role: Role) -> str:
        """The model a role uses (providers with one model for both: model_name)."""
        return self.model_name

    async def generate_structured[M: BaseModel](
        self, role: Role, schema: type[M], messages: Messages, prompt_version: str
    ) -> M:
        """Ask for output matching `schema`. Invalid output gets one retry;
        a second failure raises AIUnavailable."""
        for attempt in (1, 2):
            raw = await self._complete_json(role, schema, messages)
            try:
                return schema.model_validate(raw)
            except ValidationError:
                logger.warning("Invalid %s output (attempt %d)", prompt_version, attempt)
        raise AIUnavailable("The AI returned an invalid answer. Please try again.")

    @abstractmethod
    async def _complete_json(self, role: Role, schema: type[BaseModel], messages: Messages) -> dict:
        """Provider-specific call returning the model's JSON as a dict."""


def build_llm(settings: Settings) -> LLMClient:
    # Imported lazily: tests and offline runs never load the Gemini SDK.
    if settings.llm_provider == "gemini":
        from app.ai.gemini import GeminiLLM

        return GeminiLLM(settings)
    if settings.llm_provider == "fake":
        from app.ai.fake_llm import ExtractiveFakeLLM

        return ExtractiveFakeLLM()
    raise ValueError(f"Unknown LLM_PROVIDER: {settings.llm_provider!r}")
