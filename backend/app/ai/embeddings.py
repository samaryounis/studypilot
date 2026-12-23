"""Embeddings: text -> list of 768 numbers (plan §10.2).

Nothing outside ai/ knows which provider is used: GeminiEmbedder
(ai/gemini.py) or the offline HashingEmbedder, chosen by EMBEDDING_PROVIDER.
"""

import hashlib
import math
import re
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from app.core.config import Settings

from app.db.models.content import EMBEDDING_DIM

_WORD = re.compile(r"\w+", re.UNICODE)


class Embedder(Protocol):
    @property
    def model_name(self) -> str: ...
    async def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    async def embed_query(self, text: str) -> list[float]: ...


class HashingEmbedder:
    """A stand-in for a real model: no network, no cost, deterministic.

    Each word is hashed to one of 768 positions, so texts that share words get
    similar vectors. It understands no meaning (no synonyms, no translation):
    good for building and testing the pipeline, not for real study quality.
    """

    def __init__(self, dim: int = EMBEDDING_DIM):
        self.dim = dim

    @property
    def model_name(self) -> str:
        return f"fake-hashing-v1-{self.dim}"

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    async def embed_query(self, text: str) -> list[float]:
        return self._embed(text)

    async def embed_queries(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dim
        for word in _WORD.findall(text.lower()):
            digest = hashlib.blake2b(word.encode("utf-8"), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "little") % self.dim
            sign = 1.0 if digest[4] & 1 else -1.0
            vector[index] += sign
        norm = math.sqrt(sum(v * v for v in vector))
        if norm == 0:
            # Empty text: a fixed unit vector, so cosine math stays defined.
            vector[0] = 1.0
            return vector
        return [v / norm for v in vector]


def build_embedder(settings: "Settings") -> Embedder:
    if settings.embedding_provider == "gemini":
        from app.ai.gemini import GeminiEmbedder

        return GeminiEmbedder(settings)
    if settings.embedding_provider == "fake":
        return HashingEmbedder()
    raise ValueError(f"Unknown EMBEDDING_PROVIDER: {settings.embedding_provider!r}")


async def embed_queries(embedder: Embedder, texts: list[str]) -> list[list[float]]:
    """Several search queries at once (one API call where the embedder can),
    e.g. one per question of a past paper; else one by one."""
    many = getattr(embedder, "embed_queries", None)
    if many is not None:
        return await many(texts)
    return [await embedder.embed_query(t) for t in texts]
