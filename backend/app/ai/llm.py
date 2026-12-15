"""LLMClient: the only door to a language model (plan §10.1).

Every call goes through generate_structured, so validation and the retry on
bad output live in one place. Providers implement one method, _complete_json.
Phase 2 ships only the offline ExtractiveFakeLLM; a real provider (e.g. Gemini
through LangChain) is added later, chosen by LLM_PROVIDER.
"""

import logging
import re
from abc import ABC, abstractmethod
from typing import Literal

from pydantic import BaseModel, ValidationError

from app.ai.schemas import GroundedAnswerLLM
from app.core.errors import AIUnavailable

logger = logging.getLogger(__name__)

Role = Literal["chat", "bulk"]  # stronger model for chat, cheaper one for bulk work
Messages = list[dict[str, str]]


class LLMClient(ABC):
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


_SOURCE_HEADER = re.compile(r"^\[(S\d+)\] .*$", re.MULTILINE)
_SENTENCE_END = re.compile(r"(?<=[.!?؟])\s")


class ExtractiveFakeLLM(LLMClient):
    """Offline stand-in for development: no key, no cost, no intelligence.

    For a grounded answer it copies the first sentence of the top source and
    cites it, so the whole ask → cite pipeline can be tried end to end. It does
    not understand the question; real answers need a real model.
    """

    model_name = "fake-extractive-v1"

    async def _complete_json(self, role: Role, schema: type[BaseModel], messages: Messages) -> dict:
        if schema is GroundedAnswerLLM:
            return self._grounded_answer(messages[-1]["content"])
        raise NotImplementedError(f"The fake LLM cannot produce {schema.__name__}")

    @staticmethod
    def _grounded_answer(user_message: str) -> dict:
        headers = list(_SOURCE_HEADER.finditer(user_message))
        if not headers:
            return {"status": "not_found", "answer": "", "used_sources": []}
        label = headers[0].group(1)
        end = headers[1].start() if len(headers) > 1 else user_message.rfind("SOURCES>>>")
        text = " ".join(user_message[headers[0].end() : end].split())
        # First real sentence: skip fragments like "7." from numbered lists.
        sentences = _SENTENCE_END.split(text)
        sentence = next((x for x in sentences if len(x.split()) >= 4), text)[:300]
        return {"status": "answered", "answer": f"{sentence} [{label}]", "used_sources": [label]}


def build_llm(provider: str) -> LLMClient:
    if provider == "fake":
        return ExtractiveFakeLLM()
    raise ValueError(f"Unknown LLM_PROVIDER: {provider!r}")
