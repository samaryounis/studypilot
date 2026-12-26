"""Gemini, Google's models, behind our own interfaces (plan §10).

GeminiLLM implements LLMClient and GeminiEmbedder implements Embedder, so
nothing outside ai/ knows Gemini is used. Both go through LangChain's Gemini
integration (langchain-google-genai), as the spec chose, so a second provider
is one more small class like these.
"""

import logging
from collections.abc import AsyncIterator

from langchain_core.callbacks import UsageMetadataCallbackHandler
from langchain_core.exceptions import OutputParserException
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from pydantic import BaseModel

from app.ai.llm import LLMClient, Messages, Reply, Role
from app.ai.usage import CallUsage
from app.core.config import Settings
from app.core.errors import AIUnavailable
from app.db.models.content import EMBEDDING_DIM

logger = logging.getLogger(__name__)

BUSY_MESSAGE = "The AI service is busy or unreachable right now. Please try again in a minute."


class GeminiLLM(LLMClient):
    """If a role's model fails (overloaded, timed out), the fallback model gets
    one try before the student sees an error: free-tier models are sometimes
    "experiencing high demand" for minutes at a time."""

    def __init__(self, settings: Settings):
        self._models = {
            "chat": settings.llm_chat_model,
            "bulk": settings.llm_bulk_model,
            "pages": settings.llm_bulk_model,
        }
        self._fallback = settings.llm_fallback_model

        def client(name: str, timeout: int) -> ChatGoogleGenerativeAI:
            return ChatGoogleGenerativeAI(
                model=name,
                google_api_key=settings.google_api_key,
                thinking_level="low",  # answers come from given slides; speed matters more
                timeout=timeout,
                max_retries=1,  # one SDK retry; then the fallback model, not a long wait
            )

        self._clients = {
            name: client(name, settings.llm_timeout_sec)
            for name in {*self._models.values(), self._fallback}
        }
        # Reading a whole exam paper from its pages is one long reply: more time.
        self._page_clients = {
            name: client(name, settings.llm_pages_timeout_sec)
            for name in {settings.llm_bulk_model, self._fallback}
        }
        self.model_name = settings.llm_bulk_model

    def model_for(self, role: Role) -> str:
        return self._models[role]

    async def _complete_json(self, role: Role, schema: type[BaseModel], messages: Messages) -> dict:
        clients = self._page_clients if role == "pages" else self._clients
        for model in dict.fromkeys([self._models[role], self._fallback]):  # each once
            # Gemini's native structured output: the reply must match the JSON
            # schema. LLMClient still validates it with Pydantic.
            runnable = clients[model].with_structured_output(
                schema.model_json_schema(), method="json_schema"
            )
            counted = UsageMetadataCallbackHandler()  # the tokens Gemini reports
            try:
                result = await runnable.ainvoke(messages, config={"callbacks": [counted]})
            except OutputParserException:
                # Unreadable JSON: LLMClient treats it as invalid and retries once.
                return Reply({}, _usage(model, counted))
            except Exception as exc:  # overloaded, rate-limited, timed out
                logger.warning("Gemini %s (%s) failed: %s", model, role, exc)
                continue
            return Reply(result if isinstance(result, dict) else {}, _usage(model, counted))
        raise AIUnavailable(BUSY_MESSAGE)

    async def _stream_json(
        self, role: Role, schema: type[BaseModel], messages: Messages
    ) -> AsyncIterator[dict]:
        """The JSON reply as it is written: LangChain parses the unfinished
        JSON, so each item is the whole reply so far. If a model fails, even
        halfway, the fallback model starts the reply again."""
        for model in dict.fromkeys([self._models[role], self._fallback]):
            runnable = self._clients[model].with_structured_output(
                schema.model_json_schema(), method="json_schema"
            )
            counted = UsageMetadataCallbackHandler()
            last: dict = {}
            try:
                async for partial in runnable.astream(messages, config={"callbacks": [counted]}):
                    if isinstance(partial, dict):
                        last = partial
                        yield partial
            except OutputParserException:
                # Unreadable JSON: LLMClient treats it as invalid and retries once.
                yield Reply({}, _usage(model, counted))
                return
            except Exception as exc:  # overloaded, rate-limited, timed out
                logger.warning("Gemini %s (%s) stream failed: %s", model, role, exc)
                continue
            yield Reply(last, _usage(model, counted))  # the whole reply again, with its tokens
            return
        raise AIUnavailable(BUSY_MESSAGE)


def _usage(model: str, counted: UsageMetadataCallbackHandler) -> CallUsage:
    found = counted.usage_metadata.values()
    return CallUsage(
        model,
        input_tokens=sum(u.get("input_tokens", 0) for u in found),
        output_tokens=sum(u.get("output_tokens", 0) for u in found),
    )


class GeminiEmbedder:
    """768 numbers per text. Documents and queries use different task types,
    which Gemini tunes for retrieval (a question vs. the passage answering it)."""

    def __init__(self, settings: Settings):
        self._model = settings.embedding_model
        self._client = GoogleGenerativeAIEmbeddings(
            model=settings.embedding_model,
            google_api_key=settings.google_api_key,
            output_dimensionality=EMBEDDING_DIM,
        )

    @property
    def model_name(self) -> str:
        return f"{self._model}-{EMBEDDING_DIM}"

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        try:
            return await self._client.aembed_documents(
                texts, task_type="RETRIEVAL_DOCUMENT", output_dimensionality=EMBEDDING_DIM
            )
        except Exception as exc:
            logger.warning("Gemini embedding failed: %s", exc)
            raise AIUnavailable(BUSY_MESSAGE) from exc

    async def embed_query(self, text: str) -> list[float]:
        try:
            return await self._client.aembed_query(
                text, task_type="RETRIEVAL_QUERY", output_dimensionality=EMBEDDING_DIM
            )
        except Exception as exc:
            logger.warning("Gemini embedding failed: %s", exc)
            raise AIUnavailable(BUSY_MESSAGE) from exc

    async def embed_queries(self, texts: list[str]) -> list[list[float]]:
        """Like embed_query for many texts, in batched calls."""
        try:
            return await self._client.aembed_documents(
                texts, task_type="RETRIEVAL_QUERY", output_dimensionality=EMBEDDING_DIM
            )
        except Exception as exc:
            logger.warning("Gemini embedding failed: %s", exc)
            raise AIUnavailable(BUSY_MESSAGE) from exc
