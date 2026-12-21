"""Roadmap rules (spec §5.5 P4 and §5.7), plain code with no I/O.

The AI proposes topics as page ranges; it is imperfect, so the ranges are
repaired here: kept inside the file, put in page order, never overlapping,
and every content slide it forgot is given to the topic just before it.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass, field

from app.domain.mastery import is_generic_title

MAX_TOPICS = 25
SLIDES_PER_TOPIC = 6  # about one topic per 6 slides
SMALL_FILE = 3  # this many content slides or fewer: one topic, no AI call
MINUTES_PER_SLIDE = 2
MAX_MINUTES = 240


@dataclass(frozen=True)
class OutlinePage:
    """One outline line: a slide, or a few short slides kept together."""

    page: int
    title: str | None
    first_line: str
    quizzable: bool  # enough text to ask a question about
    page_end: int | None = None  # last slide when several are kept together

    @property
    def last(self) -> int:
        return self.page_end or self.page


@dataclass
class TopicPlan:
    name: str
    summary: str
    page_from: int
    page_to: int
    prereqs: list[int] = field(default_factory=list)  # indexes of earlier topics
    est_minutes: int = 0


def topic_range(content_pages: int) -> tuple[int, int, int]:
    """How many topics to ask for (fewest, about, most): about one per 6
    slides, at most 25. Without "about", models make 2 big topics."""
    low = max(1, min(MAX_TOPICS, math.ceil(content_pages / 9)))
    high = max(low, min(MAX_TOPICS, math.ceil(content_pages / 3)))
    about = min(high, max(low, round(content_pages / SLIDES_PER_TOPIC)))
    return low, about, high


def content_pages(outline: Sequence[OutlinePage]) -> list[OutlinePage]:
    """Slides worth studying: not a title/agenda/thanks slide, not empty.
    An untitled slide with text is content (a worked example, a proof)."""
    return [p for p in outline if p.quizzable and not (p.title and is_generic_title(p.title))] or [
        p for p in outline if p.quizzable
    ]


def single_topic(outline: Sequence[OutlinePage], file_name: str) -> TopicPlan | None:
    """For a small file: one topic named after its first real slide title."""
    if not outline:
        return None
    pages = content_pages(outline) or list(outline)
    name = next(
        (p.title for p in pages if p.title and not is_generic_title(p.title)),
        file_name.rsplit(".", 1)[0],
    )
    return TopicPlan(
        name=clip_name(name),
        summary="",
        page_from=pages[0].page,
        page_to=pages[-1].last,
        est_minutes=estimate(len(pages), 0),
    )


def clip_name(name: str, words: int = 8, chars: int = 120) -> str:
    return " ".join(name.split()[:words])[:chars].strip()


def estimate(slides: int, proposed: int) -> int:
    """The AI's estimate when it is sensible, else 2 minutes a slide."""
    low, high = max(1, slides // 2), min(MAX_MINUTES, max(5, slides * 6))
    if low <= proposed <= high:
        return proposed
    return min(MAX_MINUTES, max(1, slides * MINUTES_PER_SLIDE))


def repair(plans: Sequence[TopicPlan], outline: Sequence[OutlinePage]) -> list[TopicPlan]:
    """Valid, ordered, non-overlapping topics covering every content slide.
    Ranges are snapped to outline lines, so a topic never starts inside slides
    kept together. Empty when nothing usable came back (the caller falls back)."""
    if not outline:
        return []
    first, last = outline[0].page, outline[-1].last
    content = {p.page for p in content_pages(outline)}
    indexed = []
    for i, plan in enumerate(plans):
        lo, hi = max(first, plan.page_from), min(last, plan.page_to)
        if lo <= hi and plan.name.strip():
            indexed.append((i, plan, lo, hi))
    indexed.sort(key=lambda item: (item[2], item[3]))

    kept: list[tuple[int, TopicPlan, int, int]] = []
    for i, plan, lo, hi in indexed:
        if kept:
            lo = max(lo, kept[-1][3] + 1)  # no overlap with the one before
        if lo > hi or not any(lo <= p <= hi for p in content):
            continue  # nothing left, or only title/agenda slides
        kept.append((i, plan, lo, hi))
    if not kept:
        return []

    # Forgotten content slides join the topic before them (or the first one).
    ranges = [[lo, hi] for _, _, lo, hi in kept]
    for page in sorted(content):
        if any(lo <= page <= hi for lo, hi in ranges):
            continue
        before = [r for r in ranges if r[1] < page]
        if before:
            before[-1][1] = page
        else:
            ranges[0][0] = page
    # Extending a range never crosses the next one: the gap it fills lies
    # between the two, and the next range starts after the forgotten slide.

    starts = [p.page for p in outline]
    end_of = {p.page: p.last for p in outline}
    for r in ranges:
        r[0] = min(s for s in starts if s >= r[0])  # a content slide is in range
        r[1] = end_of[max(s for s in starts if s <= r[1])]

    position = {orig: new for new, (orig, _, _, _) in enumerate(kept)}
    out = []
    for new, ((_, plan, _, _), (lo, hi)) in enumerate(zip(kept, ranges, strict=True)):
        slides = sum(1 for p in content if lo <= p <= hi)
        prereqs = sorted({position[j] for j in plan.prereqs if j in position and position[j] < new})
        out.append(
            TopicPlan(
                name=clip_name(plan.name),
                summary=plan.summary.strip()[:400],
                page_from=lo,
                page_to=hi,
                prereqs=prereqs,
                est_minutes=estimate(slides, plan.est_minutes),
            )
        )
    return out


@dataclass(frozen=True)
class TopicStanding:
    progress: float  # 0-1: share of its slides the student was quizzed on
    mastery: float | None  # 0-1: average latest score on its questions
    answered: int
    weight: int  # its slides, for course totals


def topic_standing(
    slides: set[int], answers: Sequence[tuple[int, float]], done: bool
) -> TopicStanding:
    """slides: the topic's quizzable slides; answers: (slide, latest score) of
    each question from the topic the student answered. Marked done is 100%."""
    covered = {page for page, _ in answers} & slides
    progress = 1.0 if done else (len(covered) / len(slides) if slides else 0.0)
    scores = [score for _, score in answers]
    mastery = sum(scores) / len(scores) if scores else None
    return TopicStanding(progress, mastery, len(answers), max(1, len(slides)))


def course_totals(standings: Sequence[TopicStanding]) -> tuple[float, float | None]:
    """Progress and mastery for the whole course, weighted by slides (spec §5.7)."""
    weight = sum(s.weight for s in standings)
    progress = sum(s.progress * s.weight for s in standings) / weight if weight else 0.0
    rated = [s for s in standings if s.mastery is not None]
    rated_weight = sum(s.weight for s in rated)
    mastery = (
        sum(s.mastery * s.weight for s in rated) / rated_weight  # type: ignore[operator]
        if rated
        else None
    )
    return progress, mastery
