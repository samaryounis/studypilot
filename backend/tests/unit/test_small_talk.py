import pytest

from app.domain.small_talk import small_talk_reply


@pytest.mark.parametrize(
    ("message", "starts"),
    [
        ("السلام عليكم", "وعليكم السلام"),
        ("السلامُ عليكمْ!", "وعليكم السلام"),  # vowel marks, punctuation
        ("سلام", "وعليكم السلام"),
        ("هلا", "أهلاً"),
        ("هلااا 👋", "أهلاً"),  # stretched, emoji
        ("يا هلا", "أهلاً"),
        ("أهلاً وسهلاً", "أهلاً"),
        ("شكراً جزيلاً", "العفو"),
        ("هلا، شكرا", "العفو"),  # thanks wins over hello
        ("صباح الخير يا بوت", "صباح النور"),
        ("ازيك عامل ايه", "الحمد لله"),
        ("مع السلامة", "مع السلامة"),
        ("Hi", "Hi!"),
        ("hiii!!", "Hi!"),
        ("Thank you so much", "You're welcome"),
        ("What's up?", "I'm doing well"),
        ("good morning", "Good morning"),
    ],
)
def test_greetings_get_a_ready_reply(message, starts):
    assert small_talk_reply(message).startswith(starts)


@pytest.mark.parametrize(
    "message",
    [
        "",
        "hi, what is 3NF?",  # a greeting with a real question
        "السلام عليكم، يعني ايه normalization؟",
        "ما هو 3NF",
        "thanks, and what about BCNF?",
        "hello world program example",
        "Hi " * 30,
    ],
)
def test_anything_more_than_a_greeting_goes_the_normal_way(message):
    assert small_talk_reply(message) is None
