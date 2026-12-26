import pytest

from app.domain.study_intent import StudyRequest, finished_section, study_request


@pytest.mark.parametrize(
    ("message", "hint"),
    [
        ("Where do I start?", None),
        ("where should i begin", None),
        ("What should I study first?", None),
        ("Study with me", None),
        ("let's study!", None),
        ("Help me study sorting", "sorting"),
        ("where do I start with Hash Tables?", "hash tables"),
        ("I'm studying Databases now, where do I start?", "databases"),
        ("I’m studying the trees, where should I start?", "trees"),
        ("ابدأ منين؟", None),
        ("أبدأ منين", None),
        ("بذاكر الـ normalization دلوقتي، أبدأ منين؟", "normalization"),
        ("اذاكر ايه الاول", None),
        ("ذاكر معايا", None),
        ("يلا نذاكر", None),
        ("عايزة اذاكر sorting", "sorting"),
    ],
)
def test_asking_to_study(message, hint):
    assert study_request(message) == StudyRequest(hint=hint)


@pytest.mark.parametrize(
    "message",
    [
        "In merge sort, where do I start the recursion?",
        "I'm studying for the final, explain recursion",
        "بذاكر الفصل ده ومش فاهمة الـ recursion",
        "What is a heap?",
        "ايه علاقة الكاش بذاكرة الجهاز؟",
        "let's study, but first explain big O",
        "",
        "where do I start? " + "x" * 200,
    ],
)
def test_questions_stay_with_the_tutor(message):
    assert study_request(message) is None


@pytest.mark.parametrize(
    "message",
    [
        "I finished",
        "done",
        "Done with this section!",
        "ok I'm done",
        "خلصت",
        "خلصتها",
        "خلاص خلصت السكشن",
    ],
)
def test_saying_the_section_is_done(message):
    assert finished_section(message)


@pytest.mark.parametrize(
    "message",
    [
        "I finished the lab but don't get pointers",
        "خلصت المحاضرة ومش فاهمة الـ heap",
        "Is it done?",
    ],
)
def test_other_messages_are_not_done(message):
    assert not finished_section(message)
