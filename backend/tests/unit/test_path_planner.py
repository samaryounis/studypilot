import pytest

from app.domain.path_planner import (
    PathTopic,
    SectionResult,
    SessionTotals,
    build_study_path,
    explain_order,
    join_names,
    next_steps,
    preferred_difficulty,
    section_title,
    session_totals,
    split_pages,
)

NAMES = {
    "er": "ER Diagrams",
    "rel": "Relational Model",
    "sql": "SQL Basics",
    "norm": "Normalization",
    "tx": "Transactions",
}


def plain(text):
    """The sentence without the invisible direction marks around names."""
    if isinstance(text, list):
        return [plain(t) for t in text]
    return text.replace("\u2068", "").replace("\u2069", "")


def _topic(key, *, mastery=None, done=False, prereqs=(), pages=(1, 5)):
    return PathTopic(key, NAMES[key], pages[0], pages[1], tuple(prereqs), mastery, done)


def test_sections_are_3_to_8_slides_and_cover_the_topic_in_order():
    for count in range(1, 60):
        ranges = split_pages(10, 10 + count - 1)
        sizes = [b - a + 1 for a, b in ranges]
        assert sum(sizes) == count
        assert ranges[0][0] == 10 and ranges[-1][1] == 10 + count - 1
        assert all(nxt[0] == prev[1] + 1 for prev, nxt in zip(ranges, ranges[1:], strict=False))
        assert max(sizes) - min(sizes) <= 1  # as even as possible
        assert max(sizes) <= 8
        if count >= 3:
            assert min(sizes) >= 3


def test_sections_are_about_ten_minutes_of_reading():
    assert split_pages(1, 6) == [(1, 6)]
    assert split_pages(1, 8) == [(1, 4), (5, 8)]
    assert split_pages(1, 13) == [(1, 5), (6, 9), (10, 13)]
    assert split_pages(4, 5) == [(4, 5)]  # a short topic stays whole


def test_follows_the_roadmap_and_skips_what_is_already_mastered():
    plan = build_study_path(
        [
            _topic("er", mastery=0.9, done=True),  # mastered: skipped
            _topic("rel", mastery=0.6, done=True),  # done but weak: studied again
            _topic("sql", mastery=0.95),  # good score, not finished: studied
            _topic("norm", done=True),  # marked done, never quizzed: studied
            _topic("tx", mastery=0.8, done=True),  # exactly 80%: skipped
        ]
    )
    assert plan.topics == ["rel", "sql", "norm"]
    assert plan.skipped == ["er", "tx"]
    assert plan.prereq is None


def test_a_chosen_topic_is_studied_even_if_mastered_and_the_path_goes_on_from_it():
    topics = [
        _topic("er"),
        _topic("rel", mastery=0.9, done=True),
        _topic("sql", mastery=0.9, done=True),
        _topic("norm"),
    ]
    plan = build_study_path(topics, start="rel")
    assert plan.topics == ["rel", "norm"]  # ER Diagrams came before: not on the path
    assert plan.skipped == ["sql"]
    assert build_study_path(topics, start="rel", restudy=True).topics == ["rel", "sql", "norm"]
    assert build_study_path(topics, restudy=True).topics == ["er", "rel", "sql", "norm"]
    with pytest.raises(KeyError):
        build_study_path(topics, start="nope")


def test_a_weak_prerequisite_comes_first_but_only_one():
    topics = [
        _topic("er", mastery=0.45),
        _topic("rel", mastery=0.3, prereqs=["er"]),
        _topic("sql", mastery=0.9, done=True),
        _topic("norm", prereqs=["er", "rel"]),
        _topic("tx", prereqs=["sql"]),
    ]
    plan = build_study_path(topics, start="norm")
    assert plan.topics == ["rel", "norm", "tx"]  # the weakest one; not its own prerequisite
    assert plan.prereq == "rel"

    # Never quizzed is unknown, not weak; 50% or more is fine.
    unknown = [_topic("er"), _topic("rel", mastery=0.5), _topic("norm", prereqs=["er", "rel"])]
    assert build_study_path(unknown, start="norm").topics == ["norm"]
    # A prerequisite she knows well is not added.
    assert build_study_path(topics, start="tx").topics == ["tx"]


def test_sections_follow_the_topics():
    plan = build_study_path(
        [_topic("rel", pages=(3, 10)), _topic("sql", pages=(11, 15))], restudy=True
    )
    assert [(s.key, s.part, s.parts, s.page_from, s.page_to) for s in plan.sections] == [
        ("rel", 1, 2, 3, 6),
        ("rel", 2, 2, 7, 10),
        ("sql", 1, 1, 11, 15),
    ]
    assert section_title("Relational Model", 2, 2) == "Relational Model (2/2)"
    assert section_title("SQL Basics", 1, 1) == "SQL Basics"


def test_nothing_left_to_study():
    plan = build_study_path([_topic("er", mastery=0.9, done=True)])
    assert plan.topics == [] and plan.sections == []
    assert explain_order(plan, NAMES) == ""


def test_why_this_order():
    topics = [
        _topic("er", mastery=0.9, done=True),
        _topic("rel", mastery=0.2),
        _topic("norm", prereqs=["rel"]),
        _topic("tx", mastery=0.85, done=True),
    ]
    assert plain(explain_order(build_study_path(topics, start="norm"), NAMES)) == (
        "Start with Relational Model because Normalization builds on it, "
        "and your score on Relational Model is under 50%. "
        "Skipping 1 topic you already know well (80% or more)."
    )
    assert plain(explain_order(build_study_path(topics), NAMES)) == (
        "Starting with Relational Model, the first topic in your course's order "
        "you haven't mastered yet. Skipping 2 topics you already know well (80% or more)."
    )
    assert plain(explain_order(build_study_path(topics, start="tx"), NAMES)) == (
        "Starting with Transactions, as you asked."
    )
    assert plain(explain_order(build_study_path(topics, restudy=True), NAMES)) == (
        "Going over everything again from the first topic, ER Diagrams."
    )


def test_quiz_difficulty_follows_mastery():
    assert preferred_difficulty(None) is None
    assert preferred_difficulty(0.81) == "hard"
    assert preferred_difficulty(0.8) is None
    assert preferred_difficulty(0.4) is None
    assert preferred_difficulty(0.39) == "easy"


def test_the_session_adds_up():
    results = [
        SectionResult("rel", True, 1.0),
        SectionResult("rel", True, 0.5),  # under 70%: a weak topic
        SectionResult("sql", True, None),  # no quiz: done, but no score
        SectionResult("norm", True, 0.6),
        SectionResult("norm", True, 0.3),
        SectionResult("tx", False, None),
    ]
    totals = session_totals(results, NAMES)
    assert totals.sections_done == 5
    assert totals.avg_score == pytest.approx(0.6)
    assert totals.weak_topics == ["Relational Model", "Normalization"]
    assert plain(next_steps(totals, "Transactions")) == [
        "Go over Relational Model and Normalization again: "
        "the questions you missed are waiting in Review.",
        "Next time, continue with Transactions.",
    ]

    perfect = session_totals([SectionResult("rel", True, 0.9)], NAMES)
    assert perfect.weak_topics == []
    assert plain(next_steps(perfect, None)) == [
        "You finished this path. A mock exam is a good way to check the whole course."
    ]
    nothing = session_totals([SectionResult("rel", False, None)], NAMES)
    assert nothing.avg_score is None and nothing.sections_done == 0
    assert plain(next_steps(nothing, "Relational Model")) == ["Start with Relational Model."]


def test_join_names():
    assert join_names([]) == ""
    assert join_names(["A"]) == "A"
    assert join_names(["A", "B"]) == "A and B"
    assert join_names(["A", "B", "C"]) == "A, B and C"
    assert join_names(["A", "B", "C", "D", "E"]) == "A, B, C and 2 more"


def test_names_keep_their_own_direction():
    """Invisible marks around each name, so an Arabic topic name in the English
    sentence shows in the right order."""
    topics = [PathTopic("ar", "الصيغة الطبيعية الثالثة 3NF", 1, 4)]
    plan = build_study_path(topics)
    assert "\u2068الصيغة الطبيعية الثالثة 3NF\u2069" in explain_order(plan, {"ar": topics[0].name})
    totals = SessionTotals(sections_done=1, avg_score=0.5, weak_topics=["أ", "ب"])
    assert next_steps(totals, "ج")[0].startswith("Go over \u2068أ\u2069 and \u2068ب\u2069 again")
