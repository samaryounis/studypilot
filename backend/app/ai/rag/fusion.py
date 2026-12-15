"""Reciprocal Rank Fusion: merge several ranked lists into one (spec §5.2.2).

Each list votes 1 / (k + rank) for every item it contains; votes are summed.
Items ranked high by either search, or found by both, rise to the top. It needs
no tuning because it only looks at positions, never at raw scores (which are
not comparable between vector and keyword search).
"""

from collections.abc import Hashable, Sequence


def reciprocal_rank_fusion[T: Hashable](
    ranked_lists: Sequence[Sequence[T]], k: int = 60
) -> list[tuple[T, float]]:
    scores: dict[T, float] = {}
    for ranked in ranked_lists:
        seen: set[T] = set()
        for rank, item in enumerate(ranked, start=1):
            if item in seen:
                continue  # a duplicate inside one list gets no second vote
            seen.add(item)
            scores[item] = scores.get(item, 0.0) + 1.0 / (k + rank)
    # Highest score first. Python's sort is stable, so ties keep the order in
    # which items were first seen (dicts remember insertion order).
    return sorted(scores.items(), key=lambda kv: -kv[1])
