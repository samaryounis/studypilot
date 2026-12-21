"""Mastery rules (spec §5.7, simplified for the MVP: there are no topics yet,
so the unit is the question, and weak spots are grouped by source slide).
Plain code, no I/O."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

CORRECT = "correct"


def course_mastery(latest_scores: Sequence[float]) -> float | None:
    """The average of the student's latest score on each question they have
    answered. None before the first answer."""
    if not latest_scores:
        return None
    return sum(latest_scores) / len(latest_scores)


def mastery_change(now: float | None, before: float | None) -> float | None:
    """How much mastery moved since a week ago. None when there was nothing
    to compare with (no answers before that)."""
    if now is None or before is None:
        return None
    return now - before


@dataclass(frozen=True)
class MissedQuestion:
    """A question whose latest answer was not fully right, and its slide."""

    group: object  # what groups the misses: the source slide
    recency: float  # when it was last answered (a timestamp): newer first


def is_missed(verdict: str) -> bool:
    """Wrong and partly right both need review."""
    return verdict != CORRECT


def rank_weak(misses: Iterable[MissedQuestion], limit: int) -> list[tuple[object, int]]:
    """Groups misses by slide: most misses first, then the most recent."""
    counts: dict[object, int] = {}
    latest: dict[object, float] = {}
    for miss in misses:
        counts[miss.group] = counts.get(miss.group, 0) + 1
        latest[miss.group] = max(latest.get(miss.group, miss.recency), miss.recency)
    ranked = sorted(counts, key=lambda g: (-counts[g], -latest[g]))
    return [(g, counts[g]) for g in ranked[:limit]]
