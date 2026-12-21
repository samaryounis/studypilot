import pytest

from app.domain.scoring import (
    is_blank_answer,
    quiz_score,
    score_choice,
    score_multi,
    verdict_to_score,
)


@pytest.mark.parametrize(
    "text",
    [
        None,
        "",
        "   ",
        "I don't know",
        "i dont know.",
        "IDK",
        "no idea!",
        "مش عارفة",
        "لا أعرف",
        "?",
    ],
)
def test_blank_answers(text):
    assert is_blank_answer(text)


@pytest.mark.parametrize("text", ["T(n) = 2T(n/2) + n", "I know: pivot", "No", "0"])
def test_real_answers_are_not_blank(text):
    assert not is_blank_answer(text)


def test_score_choice():
    assert score_choice(2, 2) == ("correct", 1.0)
    assert score_choice(1, 2) == ("wrong", 0.0)
    assert score_choice(None, 0) == ("wrong", 0.0)


@pytest.mark.parametrize(
    ("verdict", "hint", "score"),
    [
        ("correct", None, 1.0),
        ("correct", 0.1, 1.0),  # the LLM's hint cannot lower a correct verdict
        ("wrong", 0.9, 0.0),  # ...or raise a wrong one
        ("partially_correct", None, 0.5),
        ("partially_correct", 0.6, 0.6),
        ("partially_correct", 0.05, 0.25),  # clamped up
        ("partially_correct", 1.0, 0.75),  # clamped down
    ],
)
def test_verdict_to_score(verdict, hint, score):
    assert verdict_to_score(verdict, hint) == score


def test_unknown_verdict_raises():
    with pytest.raises(ValueError):
        verdict_to_score("excellent")


def test_quiz_score():
    assert quiz_score([1.0, 0.5, 0.0]) == 0.5
    assert quiz_score([]) == 0.0


def test_generation_counts_top_up_and_cap():
    from collections import Counter

    from app.services.quiz_service import QuizService

    counts = QuizService._generation_counts
    assert counts(Counter({"mcq": 1, "short": 2})) == {"mcq": 1, "short": 2}
    assert counts(Counter({"short": 1})) == {"short": 3}
    assert counts(Counter({"mcq": 1})) == {"mcq": 3}
    assert counts(Counter({"mcq": 40})) == {"mcq": 40}
    assert sum(counts(Counter({"mcq": 200})).values()) == 102  # 99 + 3 spares


def test_score_multi_gives_credit_for_each_right_pick_minus_wrong_ones():
    assert score_multi([0, 2], [2, 0]) == ("correct", 1.0)
    assert score_multi([0], [0, 2]) == ("partially_correct", 0.5)
    assert score_multi([0, 1], [0, 1, 2]) == ("partially_correct", 0.67)
    assert score_multi([0, 1, 3], [0, 1, 2]) == ("partially_correct", 0.33)  # 2 right, 1 wrong
    assert score_multi([0, 1, 2, 3], [0, 1]) == ("wrong", 0.0)  # ticking everything
    assert score_multi([3], [0, 1]) == ("wrong", 0.0)
    assert score_multi(None, [0, 1]) == ("wrong", 0.0)
    assert score_multi([], [0, 1]) == ("wrong", 0.0)
