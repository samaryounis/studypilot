from app.domain.mastery import (
    MissedQuestion,
    course_mastery,
    is_missed,
    mastery_change,
    rank_weak,
)


def test_mastery_is_the_average_latest_score():
    assert course_mastery([]) is None
    assert course_mastery([1.0, 0.0, 0.5, 1.0]) == 0.625


def test_change_needs_something_to_compare_with():
    assert mastery_change(0.7, None) is None
    assert mastery_change(None, 0.5) is None
    assert round(mastery_change(0.7, 0.5), 6) == 0.2


def test_partly_right_still_needs_review():
    assert is_missed("wrong") and is_missed("partially_correct")
    assert not is_missed("correct")


def test_weak_slides_most_misses_first_then_newest():
    misses = [
        MissedQuestion("a", 1), MissedQuestion("b", 5), MissedQuestion("b", 2),
        MissedQuestion("c", 9), MissedQuestion("d", 3),
    ]  # fmt: skip
    assert rank_weak(misses, 3) == [("b", 2), ("c", 1), ("d", 1)]
