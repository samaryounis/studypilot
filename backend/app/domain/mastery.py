"""Mastery rules (spec §5.7, simplified for the MVP: there are no topics yet,
so the unit is the question, and weak spots are grouped by source slide).
Plain code, no I/O."""

import re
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


# Slide titles that name no topic: an agenda, a summary, a closing slide.
_GENERIC = re.compile(
    r"^(today('?s)?( (lecture|agenda|topics?|class|plan|outline))?|agenda|outline|overview"
    r"|intro(duction)?|summary|recap|review|questions?|any questions|q ?& ?a|thank you|thanks"
    r"|(table of )?contents|(learning )?objectives|goals|references|the end|discussion"
    r"|(lecture|week|chapter|part|session) ?\d+"
    r"|اليوم|المحتويات|المحتوى|ملخص|الملخص|أسئلة|اسئلة|شكرا|شكراً|مقدمة|المقدمة)$"
)


def is_generic_title(title: str | None) -> bool:
    """True for an empty title or one like "Today" or "Outline"."""
    if not title:
        return True
    normalized = " ".join(re.sub(r"[^\w\s&']", " ", title.lower()).split())
    return not normalized or bool(_GENERIC.match(normalized))


def weak_spot_label(title: str | None, section_title: str | None, file_name: str, page: int) -> str:
    """What a slide to review is called: its title, else the title of its
    part of the lecture, else the file and slide number."""
    for candidate in (title, section_title):
        if not is_generic_title(candidate):
            return candidate.strip()  # type: ignore[union-attr]
    return slide_place(file_name, page)


_PARTS = re.compile(r"\s+[-–—|]\s+")
_LECTURE = re.compile(
    r"^(lecture|lec|week|chapter|ch|part|session|unit|module|محاضرة|المحاضرة)\s*\d+",
    re.IGNORECASE,
)


def slide_place(file_name: str, page: int) -> str:
    """Where a slide is, number first so it survives being cut short:
    "Software Engineering - Lecture 1.pptx", 12 → "Slide 12 - Lecture 1 -
    Software Engineering" (the lecture part of the name comes first)."""
    stem = file_name.rsplit(".", 1)[0] if "." in file_name else file_name
    stem = " ".join(stem.replace("_", " ").split()) or file_name
    parts = [p for p in _PARTS.split(stem) if p]
    lecture = [p for p in parts if _LECTURE.match(p)]
    parts = lecture[:1] + [p for p in parts if p not in lecture[:1]]
    return " - ".join([f"Slide {page}", *parts])
