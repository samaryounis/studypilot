"""The AI usage log (plan §10.1 _record_usage, spec §10.4): one llm_usage row
per call to a model, so the site admin sees who used how much.

What a call is for (its feature, and its course when known) comes with the
call: each generator knows what it does. Who asked comes from the request
(core/asker.py): passing the student down through every function only to
log it would add a parameter to dozens of functions that don't otherwise
care.

Each row is written in its own short transaction, so a call is counted even
when the request that made it fails afterwards. Writing it never fails the
call: a broken log must not break the tutor.
"""

import logging
import time
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Literal, Protocol
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.embeddings import Embedder
from app.ai.embeddings import embed_queries as embed_many
from app.core.asker import current_asker
from app.core.clock import Clock
from app.db.session import session_scope
from app.repositories.usage_repo import UsageRepository

logger = logging.getLogger(__name__)

# db.models.ops.FEATURES, as a type.
Feature = Literal[
    "chat",
    "ask",
    "quiz_gen",
    "grade",
    "flashcards",
    "roadmap",
    "summary",
    "paper",
    "planner",
    "embed",
]


def course_of(chunks: Iterable[Any]) -> UUID | None:
    """The course these slide chunks are from, for the log; None when they
    come from several courses (or there are none)."""
    found = {getattr(c, "course_id", None) for c in chunks}
    return found.pop() if len(found) == 1 else None


@dataclass(frozen=True)
class CallUsage:
    """What one call used, as the provider reports it."""

    model: str  # the model that answered (a fallback model, if the first was busy)
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass(frozen=True)
class UsageEvent:
    feature: Feature
    model: str
    prompt_version: str | None
    input_tokens: int
    output_tokens: int
    latency_ms: int
    course_id: UUID | None = None


class UsageSink(Protocol):
    async def record(self, event: UsageEvent) -> None: ...


class UsageLog:
    """Writes each call to llm_usage, with who asked and an estimated cost.

    prices: US dollars per million input and output tokens, per model
    (AI_PRICES). A model without a price gets no cost: the free tier, or
    prices nobody entered."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        prices: dict[str, tuple[float, float]],
        clock: Clock | None = None,
    ):
        self.session_factory = session_factory
        self.prices = prices
        self.clock = clock or Clock()

    async def record(self, event: UsageEvent) -> None:
        try:
            async with session_scope(self.session_factory) as session:
                await UsageRepository(session).record(
                    user_id=current_asker(),
                    course_id=event.course_id,
                    feature=event.feature,
                    model=event.model,
                    prompt_version=event.prompt_version,
                    input_tokens=event.input_tokens,
                    output_tokens=event.output_tokens,
                    cost_estimate=self.cost(event),
                    latency_ms=event.latency_ms,
                    at=self.clock.now(),
                )
        except Exception:
            logger.exception("Could not log an AI call (%s, %s)", event.feature, event.model)

    def cost(self, event: UsageEvent) -> Decimal | None:
        price = self.prices.get(event.model)
        if price is None:
            return None
        per_input, per_output = price
        dollars = (event.input_tokens * per_input + event.output_tokens * per_output) / 1_000_000
        return Decimal(str(round(dollars, 6)))


class MeteredEmbedder:
    """An Embedder whose calls are logged as "embed". Embedding APIs report
    no token counts, so the text is counted the rough way (4 characters a
    token, about right for English)."""

    def __init__(self, inner: Embedder, sink: UsageSink):
        self.inner = inner
        self.sink = sink

    @property
    def model_name(self) -> str:
        return self.inner.model_name

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return await self._metered(texts, self.inner.embed_documents(texts))

    async def embed_query(self, text: str) -> list[float]:
        return await self._metered([text], self.inner.embed_query(text))

    async def embed_queries(self, texts: list[str]) -> list[list[float]]:
        return await self._metered(texts, embed_many(self.inner, texts))

    async def _metered(self, texts: list[str], call):
        started = time.monotonic()
        result = await call
        await self.sink.record(
            UsageEvent(
                feature="embed",
                model=self.inner.model_name,
                prompt_version=None,
                input_tokens=sum(len(t) for t in texts) // 4,
                output_tokens=0,
                latency_ms=round((time.monotonic() - started) * 1000),
            )
        )
        return result
