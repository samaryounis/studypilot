"""LLMClient: the only door to a language model (plan §10.1).

Every call goes through generate_structured, so validation and the retry on
bad output live in one place. Providers implement one method, _complete_json.
stream_structured is the same call for chat replies that are shown while
they are written. Providers: GeminiLLM (ai/gemini.py) and the offline ExtractiveFakeLLM
(ai/fake_llm.py), chosen by LLM_PROVIDER.
"""

import logging
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from typing import Any, Literal

from pydantic import BaseModel, ValidationError

from app.core.config import Settings
from app.core.errors import AIUnavailable

logger = logging.getLogger(__name__)

# Stronger model for chat, cheaper one for bulk work; "pages": bulk work on
# attached pages (reading an exam paper), which takes longer.
Role = Literal["chat", "bulk", "pages"]
# {"role", "content"}; content is text, or a list of parts (text and files,
# as LangChain content blocks) when the model must look at pages (P11).
Messages = list[dict[str, Any]]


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

    async def stream_structured[M: BaseModel](
        self, role: Role, schema: type[M], messages: Messages, prompt_version: str
    ) -> AsyncIterator[dict | M]:
        """Like generate_structured, but yields the reply while it is written:
        partial dicts (each one the whole reply so far, strings cut short),
        then the validated model as the last item. A retry starts a new reply,
        so a caller showing the text must accept that it can start over."""
        for attempt in (1, 2):
            raw: dict = {}
            async for partial in self._stream_json(role, schema, messages):
                raw = partial
                yield partial
            try:
                yield schema.model_validate(raw)
                return
            except ValidationError:
                logger.warning("Invalid %s output (attempt %d)", prompt_version, attempt)
        raise AIUnavailable("The AI returned an invalid answer. Please try again.")

    async def _stream_json(
        self, role: Role, schema: type[BaseModel], messages: Messages
    ) -> AsyncIterator[dict]:
        """Partial replies as they arrive. Default: the whole reply at once."""
        yield await self._complete_json(role, schema, messages)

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
