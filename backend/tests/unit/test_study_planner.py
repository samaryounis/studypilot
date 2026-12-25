"""The study plan's rules (spec §5.6 "Study plan algorithm", F15)."""

from collections import defaultdict
from datetime import date, timedelta

from app.domain.study_planner import (
    WEEKDAYS,
    PlanTopic,
    build_plan,
    day_minutes,
    overview_text,
    planned_minutes,
    reserve_final_days,
)

MON = date(2027, 1, 4)  # a Monday


def day(n: int) -> date:
    return MON + timedelta(n)


def week(minutes: int, **days: int) -> dict[str, int]:
    return {d: days.get(d, minutes) for d in WEEKDAYS}


def topic(key: str, est: int = 30, mastery: float | None = None, **kw) -> PlanTopic:
    return PlanTopic(key, est, mastery, **kw)


def per_day(draft) -> dict[date, int]:
    out: dict[date, int] = defaultdict(int)
    for item in draft.items:
        out[item.day] += item.minutes
    return out


def learned(draft, key: str) -> int:
    return sum(i.minutes for i in draft.items if i.kind == "learn" and i.key == key)


def on(draft, d: date) -> list[tuple]:
    return [(i.kind, i.key, i.minutes) for i in draft.items if i.day == d]


def reviews(draft, key: str) -> list[date]:
    return [i.day for i in draft.items if i.kind == "review" and i.key == key]


def test_no_day_gets_more_than_its_minutes():
    shapes = [(30, None), (50, 0.3), (12, 0.6), (90, None), (24, 0.9), (40, 0.1), (8, None)]
    topics = [topic(f"t{i}", est, m) for i, (est, m) in enumerate(shapes)]
    for minutes in (10, 25, 45, 60, 120):
        for days in (1, 2, 3, 4, 5, 9, 20, 40):
            weekly = week(minutes, fri=0, sat=minutes * 2)
            draft = build_plan(MON, day(days), weekly, topics)
            for d, total in per_day(draft).items():
                assert MON <= d < day(days)
                assert total <= day_minutes(d, weekly), (minutes, days, d)


def test_study_time_grows_as_mastery_falls_and_stops_once_mastered():
    assert planned_minutes(30, None) == 54  # never quizzed: mastery 0
    assert planned_minutes(30, 0.2) == 48
    assert planned_minutes(30, 0.6) == 36
    assert planned_minutes(10, 0.75) == 11  # 10.5 rounds up
    assert planned_minutes(30, 0.8) == planned_minutes(30, 0.95) == 0
    topics = [topic("new"), topic("weak", mastery=0.2), topic("fair", mastery=0.6),
              topic("strong", mastery=0.85)]  # fmt: skip
    draft = build_plan(MON, day(30), week(120), topics)
    assert {t.key: learned(draft, t.key) for t in topics} == {
        "new": 54, "weak": 48, "fair": 36, "strong": 0
    }  # fmt: skip
    assert not draft.overloaded and draft.coverage_pct == 100 and draft.left_out == []


def test_the_last_two_days_hold_a_mock_exam_and_a_light_review_of_weak_topics():
    topics = [topic("a"), topic("b", mastery=0.5), topic("c", mastery=0.9)]
    draft = build_plan(MON, day(10), week(60), topics)
    assert (draft.mock_day, draft.review_day) == (day(8), day(9))
    assert on(draft, day(8)) == [("mock_exam", None, 60)]
    # The weakest first (no answers counts as weakest); a mastered one isn't reviewed.
    assert on(draft, day(9)) == [("review", "a", 20), ("review", "b", 20)]
    assert all(i.day < day(8) for i in draft.items if i.kind == "learn")


def test_every_topic_mastered_still_gets_a_last_look():
    draft = build_plan(MON, day(10), week(60), [topic("a", mastery=0.9), topic("b", mastery=1)])
    assert [i.key for i in draft.items if i.kind == "learn"] == []
    assert on(draft, day(9)) == [("review", "a", 20), ("review", "b", 20)]


def test_a_close_exam_puts_both_on_the_last_day():
    assert reserve_final_days([day(0), day(1), day(2)]) == (day(2), day(2))
    assert reserve_final_days([]) == (None, None)
    draft = build_plan(MON, day(3), week(60), [topic("a", 20)])
    assert on(draft, day(0)) == [("learn", "a", 36)]
    assert on(draft, day(1)) == [("review", "a", 10)]  # the 3- and 7-day ones fall too late
    assert on(draft, day(2)) == [("mock_exam", None, 30), ("review", "a", 20)]


def test_an_exam_tomorrow_is_one_day_of_mock_exam_and_review():
    draft = build_plan(MON, day(1), week(60), [topic("a")])
    assert on(draft, day(0)) == [("mock_exam", None, 30), ("review", "a", 20)]
    assert draft.overloaded and draft.coverage_pct == 0 and draft.left_out == ["a"]


def test_topics_go_in_roadmap_order_over_as_many_days_as_they_take():
    draft = build_plan(MON, day(20), week(60), [topic("a", 50), topic("b", 20)])  # 90 and 36
    assert [i for i in on(draft, day(0))] == [("learn", "a", 60)]
    assert on(draft, day(1)) == [("learn", "a", 30), ("learn", "b", 30)]
    assert on(draft, day(2)) == [("review", "a", 10), ("learn", "b", 6)]
    # Each comes back 1, 3 and 7 days after its last sitting.
    assert reviews(draft, "a")[:3] == [day(2), day(4), day(8)]
    assert reviews(draft, "b")[:3] == [day(3), day(5), day(9)]


def test_a_sitting_doesnt_begin_with_too_little_time_left():
    draft = build_plan(MON, day(20), week(70), [topic("a", 50, 0.6), topic("b", 20)])  # 60, 36
    assert on(draft, day(0)) == [("learn", "a", 60)]  # 10 minutes left: too little for b
    assert on(draft, day(1)) == [("review", "a", 10), ("learn", "b", 36)]


def test_a_short_day_still_gets_one_short_sitting():
    draft = build_plan(MON, day(10), week(10), [topic("a", 50)])
    assert on(draft, day(0)) == [("learn", "a", 10)]


def test_days_off_get_nothing_and_their_reviews_move_on():
    weekly = week(60, sat=0, sun=0)
    draft = build_plan(MON, day(14), weekly, [topic("a", 200, 0.3)])  # 300: Mon to Fri
    assert (draft.mock_day, draft.review_day) == (day(10), day(11))  # Thu and Fri
    assert on(draft, day(5)) == on(draft, day(6)) == []  # the weekend
    assert reviews(draft, "a")[:2] == [day(7), day(8)]  # Saturday's and Monday's, by Tuesday


def test_marked_done_counts_as_studied_unless_the_quizzes_say_otherwise():
    topics = [topic("a", done=True), topic("b", 20, 0.5, done=True)]
    draft = build_plan(MON, day(10), week(60), topics)
    assert learned(draft, "a") == 0
    assert learned(draft, "b") == 26


def test_an_overloaded_plan_keeps_the_weakest_and_largest_topics():
    topics = [topic("intro", 10, 0.7), topic("core", 40), topic("extra", 20, 0.6),
              topic("hard", 30, 0.2)]  # fmt: skip
    draft = build_plan(MON, day(6), week(30), topics)  # 4 days of 30 before the last two
    assert draft.overloaded and 0 < draft.coverage_pct < 100
    assert learned(draft, "core") == 72  # the weakest and largest: all of it
    assert "intro" in draft.left_out  # the strongest and smallest goes first
    assert draft.left_out == sorted(draft.left_out, key=["core", "hard", "extra", "intro"].index)
    assert all(total <= 30 for total in per_day(draft).values())


def test_made_again_it_keeps_what_was_done():
    topics = [
        topic("a", 50, studied_minutes=60),  # 90 in all: 30 to go
        topic("b", 20, studied_minutes=36, studied_on=day(-1), reviews_done=1),  # all studied
    ]
    draft = build_plan(MON, day(14), week(60), topics, used={MON: 40})
    assert per_day(draft)[MON] <= 20  # 40 of today's 60 already done
    assert learned(draft, "a") == 30 and learned(draft, "b") == 0
    assert reviews(draft, "b")[:2] == [day(2), day(6)]  # its 3- and 7-day reviews
    assert (draft.needed, draft.covered) == (126, 126)


def test_the_overview_says_how_long_what_to_watch_and_when_the_mock_is():
    topics = [topic("a"), topic("b", mastery=0.5), topic("c", mastery=0.9)]
    names = {"a": "Arrays", "b": "Binary Search", "c": "Complexity"}
    draft = build_plan(MON, day(10), week(60), topics)
    text = overview_text(draft, MON, day(10), topics, names)
    assert text.startswith("10 days until your exam on Thu, Jan 14.")
    assert "Weakest so far: Binary Search (50%), so it gets extra time." in text
    assert "Mock exam on Tue, Jan 12, then a light review of your weakest topics on" in text
    assert "Not everything fits" not in text

    tight = build_plan(MON, day(1), week(60), topics)
    text = overview_text(tight, MON, day(1), topics, names)
    assert text.startswith("1 day until your exam on Tue, Jan 5.")
    assert "On Mon, Jan 4: a mock exam and a light review" in text
    assert "this plan covers 0% of the study time you need. Left out for now: Arrays, " in text
    assert "No quiz answers on these topics yet" in text  # nothing studied: none named


def test_the_overview_names_only_weak_topics_that_are_in_the_plan():
    topics = [topic("intro", 10, 0.7), topic("core", 40), topic("extra", 20, 0.6),
              topic("hard", 30, 0.2)]  # fmt: skip
    draft = build_plan(MON, day(6), week(30), topics)
    text = overview_text(draft, MON, day(6), topics, {t.key: t.key.title() for t in topics})
    assert "Weakest so far: Extra (60%), so it gets extra time." in text  # Hard is left out
    assert "Left out for now: Hard, Intro." in text
