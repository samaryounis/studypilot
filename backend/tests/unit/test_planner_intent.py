import pytest

from app.domain.planner_intent import is_whats_due, looks_like_planner


@pytest.mark.parametrize(
    "text",
    [
        "فكرني أذاكر الفصل 3 بكرة الساعة 8",
        "ذكريني بالكويز يوم الخميس",
        "ضيفيلي ميعاد الميدتيرم 5 يناير",
        "إيه اللي عليا الأسبوع ده؟",
        "عندي تسليم assignment يوم الحد",
        "Remind me to revise recursion tomorrow at 6pm",
        "add a quiz on Thursday",
        "What do I have this week?",
        "What's due?",
    ],
)
def test_planner_messages(text):
    assert looks_like_planner(text)


@pytest.mark.parametrize(
    "text",
    [
        "What is the master theorem?",
        "اشرحلي الـ recurrence tree",
        "Give me an example of merge sort",
        "يعني إيه normalization؟",
        "Simpler please",
    ],
)
def test_study_questions_go_to_the_tutor(text):
    assert not looks_like_planner(text)


def test_whats_due_button():
    assert is_whats_due("What's due?") and is_whats_due("  whats due ")
    assert not is_whats_due("What's due this week for CS 311?")
