"""Study Partner Mode (spec §5.4, F9) as plain rules: which topics a study
session goes through, in what order and in which pieces, why, and what the
session adds up to at the end. No AI, no I/O.

A session follows the course roadmap from where it starts. A topic already
marked done with mastery of 80% or more is skipped, unless the student asks to
restudy or picked that topic herself. When the first topic builds on an
earlier one she scored under 50% on, that one comes first: only one, so a
session never turns into a chain of detours. Each topic is cut into sections
of 3 to 8 consecutive slides, about 10 minutes of reading; a section is what
"I finished this section" and its quiz are about.

The roadmap is simplified (a topic is a run of slides in one file), so a
section is a slide range of its topic's file, not a row of its own.
"""

import math
from collections.abc import Hashable, Mapping, Sequence
from dataclasses import dataclass, field

MASTERED = 0.8  # done and at least this: skipped (§5.4 step 2)
WEAK_PREREQ = 0.5  # a prerequisite under this comes first (step 3)
SECTION_SLIDES = 5  # about 10 minutes of reading at 2 minutes a slide (step 4)
MIN_SECTION, MAX_SECTION = 3, 8  # slides in a section
SECTION_PASS = 0.7  # a section quiz from this score on: mastered (§5.7)
HARD_FROM, EASY_UNDER = 0.8, 0.4  # quiz difficulty follows mastery (section quiz step 3)
SECTION_QUIZ = {"mcq": 1, "short": 2}  # the default section quiz (step 3)


@dataclass(frozen=True)
class PathTopic:
    """A roadmap topic as a session sees it. Sessions take them in roadmap order."""

    key: Hashable
    name: str
    page_from: int
    page_to: int
    prereqs: tuple[Hashable, ...] = ()  # earlier topics it builds on
    mastery: float | None = None  # None: no quiz answers on it yet
    done: bool = False  # marked done on the roadmap


@dataclass(frozen=True)
class PathSection:
    key: Hashable  # its topic
    part: int  # 1, 2… within the topic
    parts: int  # how many sections the topic has
    page_from: int
    page_to: int


@dataclass(frozen=True)
class PathPlan:
    topics: list[Hashable]  # in study order
    sections: list[PathSection]
    start: Hashable | None = None  # the topic she asked for
    prereq: Hashable | None = None  # the weak prerequisite put first
    skipped: list[Hashable] = field(default_factory=list)  # mastered, left out
    restudy: bool = False


def is_mastered(topic: PathTopic) -> bool:
    return topic.done and topic.mastery is not None and topic.mastery >= MASTERED


def build_study_path(
    topics: Sequence[PathTopic], start: Hashable | None = None, restudy: bool = False
) -> PathPlan:
    """topics: the whole roadmap, in order. With start (a topic's key), the
    path begins there and that topic is studied even if mastered; without it,
    at the first topic that still needs work. Empty when nothing does."""
    keys = [t.key for t in topics]
    if start is not None and start not in keys:
        raise KeyError(start)
    begin = keys.index(start) if start is not None else 0
    chosen: list[PathTopic] = []
    skipped: list[Hashable] = []
    for topic in topics[begin:]:
        if restudy or topic.key == start or not is_mastered(topic):
            chosen.append(topic)
        else:
            skipped.append(topic.key)

    prereq = _weak_prereq(chosen[0], topics, chosen) if chosen else None
    if prereq is not None:
        chosen.insert(0, prereq)
    sections = [
        PathSection(t.key, part, len(ranges), a, b)
        for t in chosen
        for ranges in [split_pages(t.page_from, t.page_to)]
        for part, (a, b) in enumerate(ranges, start=1)
    ]
    return PathPlan(
        topics=[t.key for t in chosen],
        sections=sections,
        start=start,
        prereq=prereq.key if prereq else None,
        skipped=skipped,
        restudy=restudy,
    )


def _weak_prereq(
    first: PathTopic, topics: Sequence[PathTopic], chosen: Sequence[PathTopic]
) -> PathTopic | None:
    """The prerequisite of the first topic with the lowest known mastery under
    50%, if it isn't on the path already. Never-quizzed ones don't count: her
    score there is unknown, not low."""
    by_key = {t.key: t for t in topics}
    on_path = {t.key for t in chosen}
    weak = [
        by_key[k]
        for k in first.prereqs
        if k in by_key
        and k not in on_path
        and by_key[k].mastery is not None
        and by_key[k].mastery < WEAK_PREREQ  # type: ignore[operator]
    ]
    return min(weak, key=lambda t: t.mastery, default=None)  # type: ignore[arg-type,return-value]


def split_pages(page_from: int, page_to: int) -> list[tuple[int, int]]:
    """A topic's slides cut into sections of about 5 slides: 3 to 8 each
    (fewer only when the topic itself is shorter), as even as possible."""
    count = page_to - page_from + 1
    parts = max(1, round(count / SECTION_SLIDES), math.ceil(count / MAX_SECTION))
    if count >= MIN_SECTION:
        parts = min(parts, count // MIN_SECTION)
    size, extra = divmod(count, parts)
    ranges, first = [], page_from
    for i in range(parts):
        last = first + size + (1 if i < extra else 0) - 1
        ranges.append((first, last))
        first = last + 1
    return ranges


def section_title(name: str, part: int, parts: int) -> str:
    """ "Normalization", or "Normalization (2/3)" for a topic cut in three."""
    return name if parts == 1 else f"{name} ({part}/{parts})"


def isolate(name: str) -> str:
    """A name kept in its own direction, so an Arabic topic name in an English
    sentence (or the other way round) is not scrambled. The marks are
    invisible."""
    return f"\u2068{name}\u2069"


def explain_order(plan: PathPlan, names: Mapping[Hashable, str]) -> str:
    """The "why this order" sentence, from the plan alone (no AI needed)."""
    if not plan.topics:
        return ""
    first = isolate(names[plan.topics[0]])
    if plan.prereq is not None:
        why = (
            f"Start with {first} because {isolate(names[plan.topics[1]])} builds on it, "
            f"and your score on {first} is under 50%."
        )
    elif plan.start is not None:
        why = f"Starting with {first}, as you asked."
    elif plan.restudy:
        why = f"Going over everything again from the first topic, {first}."
    else:
        why = (
            f"Starting with {first}, the first topic in your course's order "
            "you haven't mastered yet."
        )
    if plan.skipped:
        count = len(plan.skipped)
        topics = "topic" if count == 1 else "topics"
        why += f" Skipping {count} {topics} you already know well (80% or more)."
    return why


def preferred_difficulty(mastery: float | None) -> str | None:
    """Harder questions for a topic she knows well, easier ones for a weak one."""
    if mastery is None:
        return None
    if mastery > HARD_FROM:
        return "hard"
    if mastery < EASY_UNDER:
        return "easy"
    return None


@dataclass(frozen=True)
class SectionResult:
    key: Hashable  # its topic
    completed: bool
    score: float | None  # None: completed with no quiz (no slide text to ask about)


@dataclass(frozen=True)
class SessionTotals:
    sections_done: int
    avg_score: float | None
    weak_topics: list[str]  # in path order


def session_totals(
    results: Sequence[SectionResult], names: Mapping[Hashable, str]
) -> SessionTotals:
    """Sections done, their average quiz score, and the topics with a section
    quiz under 70% (not mastered, §5.7)."""
    done = [r for r in results if r.completed]
    scores = [r.score for r in done if r.score is not None]
    weak: list[str] = []
    for r in done:
        if r.score is not None and r.score < SECTION_PASS and names[r.key] not in weak:
            weak.append(names[r.key])
    return SessionTotals(
        sections_done=len(done),
        avg_score=sum(scores) / len(scores) if scores else None,
        weak_topics=weak,
    )


def next_steps(totals: SessionTotals, next_section: str | None) -> list[str]:
    """What to do after the session: review what went wrong, then carry on
    where it stopped, or check the whole course once the path is done."""
    steps = []
    if totals.weak_topics:
        steps.append(
            f"Go over {join_names([isolate(n) for n in totals.weak_topics])} again: "
            "the questions you missed are waiting in Review."
        )
    if next_section is not None:
        verb = "Start" if totals.sections_done == 0 else "Next time, continue"
        steps.append(f"{verb} with {isolate(next_section)}.")
    elif not totals.weak_topics:
        steps.append("You finished this path. A mock exam is a good way to check the whole course.")
    return steps


def join_names(names: Sequence[str], most: int = 3) -> str:
    """Names in a sentence: "A", "A and B", "A, B and C", "A, B, C and 2 more"."""
    if len(names) > most:
        return f"{', '.join(names[:most])} and {len(names) - most} more"
    if len(names) <= 1:
        return "".join(names)
    return f"{', '.join(names[:-1])} and {names[-1]}"
