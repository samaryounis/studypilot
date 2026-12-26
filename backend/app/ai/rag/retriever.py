"""HybridRetriever: how a question finds its slides (spec §5.2.2).

Vector search (meaning) + keyword search (exact terms), merged with RRF.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from app.ai.embeddings import Embedder
from app.ai.rag.fusion import reciprocal_rank_fusion
from app.core.types import RetrievalResult, ScoredChunk
from app.repositories.chunk_repo import ChunkRepository

CANDIDATES_PER_SEARCH = 20
MAX_TERMS = 12

_WORD = re.compile(r"\w+", re.UNICODE)

# Words that appear everywhere and would make every chunk a keyword "hit".
STOPWORDS = frozenset(
    """a an and are as at be by can do does for from how i in is it its me my of on or
    the this that these those to was were what when where which who why will with you
    your explain define tell about give
    في من على عن إلى الى ما ماذا هل هو هي هذا هذه ذلك التي الذي كيف لماذا و أو ثم مع""".split()
)


def keyword_terms(text: str) -> list[str]:
    """Distinct, meaningful words of a query, in order."""
    terms: list[str] = []
    for word in _WORD.findall(text.lower()):
        if len(word) > 1 and word not in STOPWORDS and word not in terms:
            terms.append(word)
    return terms[:MAX_TERMS]


class HybridRetriever:
    def __init__(self, chunks: ChunkRepository, embedder: Embedder):
        self.chunks = chunks
        self.embedder = embedder

    async def retrieve(
        self,
        query: str,
        course_ids: Sequence[UUID],
        material_id: UUID | None = None,
        top_k: int = 8,
        query_vector: list[float] | None = None,
    ) -> RetrievalResult:
        """query_vector: the query's embedding, when it was made beforehand
        (several queries embedded in one call)."""
        if query_vector is None:
            query_vector = await self.embedder.embed_query(query)
        # Sequential, not parallel: one database session runs one query at a time.
        vector_hits = await self.chunks.vector_search(
            course_ids, query_vector, self.embedder.model_name, CANDIDATES_PER_SEARCH, material_id
        )
        keyword_hits = await self.chunks.keyword_search(
            course_ids, keyword_terms(query), CANDIDATES_PER_SEARCH, material_id
        )

        found: dict[UUID, ScoredChunk] = {}
        for chunk, file_name, similarity in vector_hits:
            found[chunk.id] = ScoredChunk(chunk=chunk, file_name=file_name, vector_score=similarity)
        for rank, (chunk, file_name, _) in enumerate(keyword_hits, start=1):
            hit = found.setdefault(chunk.id, ScoredChunk(chunk=chunk, file_name=file_name))
            hit.keyword_rank = rank

        fused = reciprocal_rank_fusion(
            [[c.id for c, _, _ in vector_hits], [c.id for c, _, _ in keyword_hits]]
        )
        results = []
        for chunk_id, score in fused[:top_k]:
            found[chunk_id].fused_score = score
            results.append(found[chunk_id])

        return RetrievalResult(
            chunks=results,
            best_similarity=max((s for _, _, s in vector_hits), default=0.0),
            keyword_hits=len(keyword_hits),
        )


def passes_gate(result: RetrievalResult, min_similarity: float) -> bool:
    """The relevance gate: worth asking the LLM only if meaning search found
    something close enough, or keyword search found the words at all. Lives
    here because it needs the scores only retrieval has."""
    if not result.chunks:
        return False
    return result.best_similarity >= min_similarity or result.keyword_hits > 0


# How far below the best match a slide may be, by meaning, and still be listed
# for "show me the slides about X". Measured on real lectures with Gemini:
# the slides on a topic sit within ~0.07 of the best one, the rest of the
# course 0.1 or more below.
MEANING_MARGIN = 0.08


@dataclass(frozen=True)
class SlideMatches:
    hits: list[ScoredChunk]  # best first
    by_words: bool  # every hit has all the topic's words (else: closest in meaning)


def slides_about(result: RetrievalResult, topic: str, min_similarity: float) -> SlideMatches:
    """Which hits to list for "show me the slides about X". No AI reads them,
    so this choice is all the checking there is. First the slides that have
    every word of the topic; when none does (a typo, the topic in another
    language than the slides, other words), the ones closest in meaning,
    if close enough: at least min_similarity, and within MEANING_MARGIN of
    the best. A topic the slides don't cover finds nothing."""
    terms = keyword_terms(topic)
    if terms:
        worded = [
            hit
            for hit in result.chunks
            if hit.keyword_rank is not None and _has_all(hit.chunk, terms)
        ]
        if worded:
            return SlideMatches(sorted(worded, key=lambda h: h.keyword_rank), by_words=True)
    scored = [hit for hit in result.chunks if hit.vector_score is not None]
    if not scored:
        return SlideMatches([], by_words=False)
    cut = max(min_similarity, max(h.vector_score for h in scored) - MEANING_MARGIN)
    close = [hit for hit in scored if hit.vector_score >= cut]
    return SlideMatches(sorted(close, key=lambda h: -h.vector_score), by_words=False)


def _has_all(chunk, terms: list[str]) -> bool:
    """Whether the chunk's words (its title too, as keyword search reads it)
    include every term."""
    words = set(_WORD.findall(f"{chunk.title or ''} {chunk.text}".lower()))
    return all(term in words for term in terms)
