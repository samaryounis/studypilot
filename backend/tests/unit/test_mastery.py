from app.domain.mastery import (
    MissedQuestion,
    course_mastery,
    is_generic_title,
    is_missed,
    mastery_change,
    rank_weak,
    slide_place,
    weak_spot_label,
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


def test_titles_that_name_no_topic_are_generic():
    for title in ["Today", "today's lecture", "Agenda", "Outline:", "Lecture 2", "Q&A",
                  "Any questions?", "Thank you!", "ملخص", None, "  "]:  # fmt: skip
        assert is_generic_title(title), title
    for title in ["Software Lifecycle", "Today's weather API", "Master theorem"]:
        assert not is_generic_title(title), title


def test_weak_spot_label_falls_back_to_the_section_then_the_slide():
    assert weak_spot_label("Waterfall model", "Lifecycles", "L1.pdf", 3) == "Waterfall model"
    assert weak_spot_label("Today", "Requirements", "L1.pdf", 3) == "Requirements"
    assert weak_spot_label("Today", None, "L1.pdf", 3) == "Slide 3 - L1"
    assert weak_spot_label(None, "Outline", "L1.pdf", 7) == "Slide 7 - L1"


def test_a_slide_place_starts_with_the_slide_then_the_lecture():
    name = "Software Engineering - Lecture 1.pptx"
    assert slide_place(name, 12) == "Slide 12 - Lecture 1 - Software Engineering"
    assert slide_place("Lecture_4.pdf", 9) == "Slide 9 - Lecture 4"
    assert slide_place("Week 3 | Networks.pdf", 2) == "Slide 2 - Week 3 - Networks"
    assert slide_place("Normalization_AR.pptx", 1) == "Slide 1 - Normalization AR"
    assert slide_place("notes", 5) == "Slide 5 - notes"
