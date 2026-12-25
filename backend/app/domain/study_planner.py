"""Study plan (spec §5.6 "Study plan algorithm", F15) as plain rules: which
topic to study on which day until an exam. No AI, no I/O.

The study days run from the plan's first day to the day before the exam. A
day has the student's minutes for its weekday, less what she already ticked
off that day, and never gets more than that. The last one or two days with
time hold a mock exam and a light review of the weakest topics. Before them,
each topic that still needs work is studied in roadmap order, in as many
sittings as it takes, a weaker topic for longer; a topic studied to the end
comes back as a short review 1, 3 and 7 days later. When it doesn't all fit,
the plan is "overloaded": the weakest and largest topics are kept, and the
share of the study time it covers is shown.
"""

import math
from collections import defaultdict, deque
from collections.abc import Hashable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
MASTERED = 0.8  # from this mastery on, a topic needs no more study (spec §5.6)
REVIEW_GAPS = (1, 3, 7)  # days after a topic is studied
REVIEW_MINUTES = 10  # a spaced review: a short quiz or the topic's flashcards
LAST_REVIEW_TOPICS = 3  # the light review on the last day
LAST_REVIEW_MINUTES = 20  # for each of them
MIN_LAST_REVIEW = 5
MOCK_MINUTES = 60  # the most a mock exam takes in a plan
MIN_MOCK_MINUTES = 20  # the least, when it shares its day with the light review
MIN_SITTING = 15  # don't begin a sitting with less time than this left in the day

LEARN, REVIEW, MOCK_EXAM = "learn", "review", "mock_exam"


@dataclass(frozen=True)
class PlanTopic:
    """A roadmap topic as the plan sees it. Plans take them in roadmap order."""

    key: Hashable
    est_minutes: int
    mastery: float | None  # None: no quiz answers on it yet
    done: bool = False  # marked done on the roadmap
    # From earlier in the same plan, when it is made again:
    studied_minutes: int = 0  # its ticked study sittings
    studied_on: date | None = None  # the day its last sitting was ticked, once all were
    reviews_done: int = 0  # its ticked reviews


@dataclass(frozen=True)
class DraftItem:
    day: date
    kind: str  # LEARN, REVIEW or MOCK_EXAM
    key: Hashable | None  # the topic; None for the mock exam
    minutes: int


@dataclass(frozen=True)
class PlanDraft:
    items: list[DraftItem]  # by day; within a day, in the order to do them
    needed: int  # study minutes the topics need, counting the ones already done
    covered: int  # of those, the ones done or in the plan
    left_out: list[Hashable]  # topics not (fully) in the plan, the weakest first
    mock_day: date | None
    review_day: date | None  # the light review of the weakest topics

    @property
    def overloaded(self) -> bool:
        return self.covered < self.needed

    @property
    def coverage_pct(self) -> int:
        """Rounded down, so a plan that leaves anything out never says 100%."""
        return 100 if self.needed <= 0 else math.floor(100 * self.covered / self.needed)


def day_minutes(day: date, minutes_by_weekday: Mapping[str, int]) -> int:
    """The student's study minutes for that day of the week."""
    return max(0, int(minutes_by_weekday.get(WEEKDAYS[day.weekday()]) or 0))


def planned_minutes(est_minutes: int, mastery: float | None) -> int:
    """Spec §5.6 step 3: minutes × (1 + (0.8 − mastery)), a topic with no
    answers yet at mastery 0; none once it is mastered."""
    level = 0.0 if mastery is None else mastery
    if est_minutes <= 0 or level >= MASTERED:
        return 0
    return math.floor(est_minutes * (1 + MASTERED - level) + 0.5)


def still_needed(topic: PlanTopic) -> int:
    """Study minutes the topic still needs. One marked done on the roadmap
    with no quiz answers yet counts as studied."""
    if topic.done and topic.mastery is None:
        return 0
    return max(0, planned_minutes(topic.est_minutes, topic.mastery) - topic.studied_minutes)


def reserve_final_days(open_days: Sequence[date]) -> tuple[date | None, date | None]:
    """The mock exam's day and the light review's (spec §5.6 step 2), among
    the days that have time: the last two when there are four or more; with
    fewer, the last one holds both; with none, there is neither."""
    if not open_days:
        return None, None
    if len(open_days) >= 4:
        return open_days[-2], open_days[-1]
    return open_days[-1], open_days[-1]


def build_plan(
    start: date,
    exam_date: date,
    minutes_by_weekday: Mapping[str, int],
    topics: Sequence[PlanTopic],
    used: Mapping[date, int] | None = None,
) -> PlanDraft:
    """Spec §5.6 steps 1-6, from `start` to the day before the exam. topics:
    in roadmap order. used: minutes already ticked off on a day (when a plan
    is made again), which that day no longer has."""
    used = used or {}
    days = [start + timedelta(n) for n in range((exam_date - start).days)]
    room = {d: max(0, day_minutes(d, minutes_by_weekday) - used.get(d, 0)) for d in days}
    mock_day, review_day = reserve_final_days([d for d in days if room[d] > 0])
    end = mock_day or exam_date  # study and spaced reviews come before this day
    needs = {t.key: still_needed(t) for t in topics}
    rank = _weakest_first(topics, needs)
    items, placed = _fit(
        order=[t.key for t in topics if needs[t.key] > 0],
        needs=needs,
        rank={key: i for i, key in enumerate(rank)},
        days=[d for d in days if d < end],
        room=room,
        owed=_owed_reviews(topics, start, end),
        end=end,
    )
    items += _final_days(mock_day, review_day, room, topics)
    studied = sum(t.studied_minutes for t in topics)
    return PlanDraft(
        items=sorted(items, key=lambda item: item.day),  # stable: keeps each day's order
        needed=studied + sum(needs.values()),
        covered=studied + sum(placed.values()),
        left_out=[key for key in rank if placed.get(key, 0) < needs[key]],
        mock_day=mock_day,
        review_day=review_day,
    )


def _weakest_first(topics: Sequence[PlanTopic], needs: Mapping[Hashable, int]) -> list[Hashable]:
    """Most important first: the lowest mastery (none yet counts as 0), then
    the most study time needed, then the roadmap order."""
    ranked = sorted(
        enumerate(topics), key=lambda it: (it[1].mastery or 0.0, -needs[it[1].key], it[0])
    )
    return [topic.key for _, topic in ranked]


def _fit(
    *,
    order: list[Hashable],
    needs: Mapping[Hashable, int],
    rank: Mapping[Hashable, int],
    days: list[date],
    room: Mapping[date, int],
    owed: Mapping[date, list[Hashable]],
    end: date,
) -> tuple[list[DraftItem], dict[Hashable, int]]:
    """Places the topics. When they don't all fit, the weakest and largest
    are kept (spec §5.6 step 6): the least important topic is dropped until
    the rest fit, then each dropped one that fits after all is taken back,
    the most important first, and any time left goes to the most important
    topic still out, as far as it gets."""

    def place(keys: list[Hashable]) -> tuple[list[DraftItem], dict[Hashable, int]]:
        return _place(keys, needs, days, room, owed, end)

    def fits(keys: list[Hashable], placed: Mapping[Hashable, int]) -> bool:
        return all(placed.get(key, 0) >= needs[key] for key in keys)

    keep = list(order)
    items, placed = place(keep)
    while not fits(keep, placed):
        keep.remove(max(keep, key=rank.__getitem__))
        items, placed = place(keep)
    for key in sorted(set(order) - set(keep), key=rank.__getitem__):
        trial = [k for k in order if k in keep or k == key]
        trial_items, trial_placed = place(trial)
        if fits(trial, trial_placed):
            keep, items, placed = trial, trial_items, trial_placed
    out = [key for key in order if key not in keep]
    if out:
        best = min(out, key=rank.__getitem__)
        trial_items, trial_placed = place([*keep, best])
        if trial_placed.get(best, 0) > 0 and fits(keep, trial_placed):
            items, placed = trial_items, trial_placed
    return items, placed


def _place(
    keys: list[Hashable],
    needs: Mapping[Hashable, int],
    days: list[date],
    room: Mapping[date, int],
    owed: Mapping[date, list[Hashable]],
    end: date,
) -> tuple[list[DraftItem], dict[Hashable, int]]:
    """One pass over the days. Each day takes the reviews due first, then
    study sittings in order while it has room. A review that doesn't fit
    moves to the next day. A topic studied to the end comes back as reviews
    1, 3 and 7 days later, when that is before `end`."""
    items: list[DraftItem] = []
    placed: dict[Hashable, int] = defaultdict(int)
    due: dict[date, list[Hashable]] = defaultdict(list)
    for day, owed_keys in owed.items():
        due[day].extend(owed_keys)
    queue = deque([key, needs[key]] for key in keys if needs[key] > 0)
    for day in days:
        left = room[day]
        for key in due.pop(day, []):
            if left >= REVIEW_MINUTES:
                items.append(DraftItem(day, REVIEW, key, REVIEW_MINUTES))
                left -= REVIEW_MINUTES
            else:
                _add_review(due, key, day + timedelta(1), end)
        while queue and left > 0:
            key, rest = queue[0]
            sitting = min(rest, left)
            # A short day can be one short sitting; otherwise wait for tomorrow.
            if sitting < rest and sitting < min(MIN_SITTING, room[day]):
                break
            items.append(DraftItem(day, LEARN, key, sitting))
            placed[key] += sitting
            left -= sitting
            if sitting < rest:
                queue[0][1] = rest - sitting
            else:
                queue.popleft()
                for gap in REVIEW_GAPS:
                    _add_review(due, key, day + timedelta(gap), end)
    return items, placed


def _add_review(due: dict[date, list[Hashable]], key: Hashable, day: date, end: date) -> None:
    """Due that day, or the next day without a review of that topic."""
    while day < end and key in due.get(day, ()):
        day += timedelta(1)
    if day < end:
        due[day].append(key)


def _owed_reviews(
    topics: Sequence[PlanTopic], start: date, end: date
) -> dict[date, list[Hashable]]:
    """The reviews still owed by topics studied earlier in the plan (when it
    is made again), as far from their study day as usual, but not before
    `start`. One that still needs study gets its reviews when it's done."""
    due: dict[date, list[Hashable]] = defaultdict(list)
    for topic in topics:
        if topic.studied_on is None or (topic.mastery or 0.0) >= MASTERED or still_needed(topic):
            continue
        for gap in REVIEW_GAPS[topic.reviews_done :]:
            _add_review(due, topic.key, max(start, topic.studied_on + timedelta(gap)), end)
    return due


def _final_days(
    mock_day: date | None,
    review_day: date | None,
    room: Mapping[date, int],
    topics: Sequence[PlanTopic],
) -> list[DraftItem]:
    """The mock exam, then a light review of the weakest topics: the ones not
    mastered yet (all of them when every one is), the lowest mastery first
    (none yet counts as weakest), then the biggest."""
    if mock_day is None or review_day is None:
        return []
    if mock_day == review_day:
        mock = min(MOCK_MINUTES, room[mock_day], max(MIN_MOCK_MINUTES, room[mock_day] // 2))
        left = room[review_day] - mock
    else:
        mock = min(MOCK_MINUTES, room[mock_day])
        left = room[review_day]
    items = [DraftItem(mock_day, MOCK_EXAM, None, mock)]
    weak = [t for t in topics if (t.mastery or 0.0) < MASTERED] or list(topics)
    weakest = sorted(
        enumerate(weak), key=lambda it: (it[1].mastery or 0.0, -it[1].est_minutes, it[0])
    )
    for _, topic in weakest[:LAST_REVIEW_TOPICS]:
        minutes = min(LAST_REVIEW_MINUTES, left)
        if minutes < MIN_LAST_REVIEW:
            break
        items.append(DraftItem(review_day, REVIEW, topic.key, minutes))
        left -= minutes
    return items


def _pct(share: float | None) -> str:
    return f"{round((share or 0.0) * 100)}%"


_DAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def short_date(day: date) -> str:
    """ "Thu, Jan 14", whatever the server's language."""
    return f"{_DAY_NAMES[day.weekday()]}, {_MONTHS[day.month - 1]} {day.day}"


def overview_text(
    draft: PlanDraft,
    start: date,
    exam_date: date,
    topics: Sequence[PlanTopic],
    names: Mapping[Hashable, str],
) -> str:
    """The few lines above the plan, written from its numbers (the spec's
    optional P8, done by code: always right, instant and free)."""
    days = (exam_date - start).days
    lines = [f"{days} day{'s' if days != 1 else ''} until your exam on {short_date(exam_date)}."]
    studying = {item.key for item in draft.items if item.kind == LEARN}
    if draft.mock_day is None:
        lines.append("None of your study days comes before the exam: add minutes on other days.")
        return " ".join(lines)
    if not studying and not draft.left_out:
        lines.append("Every topic is mastered or done, so the plan keeps them fresh.")
    else:
        weak = sorted(  # the ones in the plan: a topic left out gets no time at all
            (t for t in topics if t.key in studying and t.mastery is not None),
            key=lambda t: t.mastery or 0.0,
        )[:2]
        if weak:
            listed = " and ".join(f"{names[t.key]} ({_pct(t.mastery)})" for t in weak)
            extra = "they get" if len(weak) > 1 else "it gets"
            lines.append(f"Weakest so far: {listed}, so {extra} extra time.")
        else:
            lines.append("No quiz answers on these topics yet, so each one gets extra time.")
    if draft.mock_day == draft.review_day:
        lines.append(
            f"On {short_date(draft.mock_day)}: a mock exam and a light review of your "
            "weakest topics."
        )
    elif draft.review_day is not None:
        lines.append(
            f"Mock exam on {short_date(draft.mock_day)}, then a light review of your "
            f"weakest topics on {short_date(draft.review_day)}."
        )
    if draft.overloaded:
        out = [names[key] for key in draft.left_out]
        listed = ", ".join(out[:3]) + (f" and {len(out) - 3} more" if len(out) > 3 else "")
        lines.append(
            f"Not everything fits: this plan covers {draft.coverage_pct}% of the study time "
            f"you need. Left out for now: {listed}. Add minutes on some days to fit more."
        )
    return " ".join(lines)
