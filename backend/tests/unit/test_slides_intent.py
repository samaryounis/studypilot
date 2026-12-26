import pytest

from app.domain.slides_intent import SlidesRequest, slides_request


@pytest.mark.parametrize(
    ("message", "topic"),
    [
        ("Show me the slides about normalization", "normalization"),
        ("show me slides on Quicksort?", "Quicksort"),
        ("Can you find the slides that cover the master theorem?", "master theorem"),
        ("Please show me the slides about “Big O”", "Big O"),
        ("give me the slides for merge sort please", "merge sort"),
        ("open the lecture on hashing", "hashing"),
        ("show me where 2NF is in the slides", "2NF"),
        ("Which slides talk about recursion trees?", "recursion trees"),
        ("which lecture covers hashing", "hashing"),
        ("What slides are about the third normal form?", "third normal form"),
        ("Where is normalization in the slides?", "normalization"),
        ("where are the slides about merge sort", "merge sort"),
        ("slides about 2NF", "2NF"),
        ("وريني السلايدز اللي عن الـ normalization", "normalization"),
        ("ورّيني السلايدز بتاعة التطبيع", "التطبيع"),
        ("فين الـ recursion في السلايدز؟", "recursion"),
        ("انهي سلايد بتتكلم عن الصيغة الطبيعية الثانية؟", "الصيغة الطبيعية الثانية"),
        ("ممكن تطلعلي السلايدز اللي فيها شرح الـ quicksort", "quicksort"),
        ("عايزة اشوف السلايدز اللي عن الـ hashing لو سمحت", "hashing"),
        ("السلايدز اللي عن الـ master theorem", "master theorem"),
        ("هاتلي المحاضرة اللي فيها الـ normalization", "normalization"),
        ("فين السلايدز بتاعت الـ merge sort", "merge sort"),
        ("وريني الـ slides بتاعة الـ BCNF", "BCNF"),
    ],
)
def test_asking_for_the_slides_about_a_topic(message, topic):
    assert slides_request(message) == SlidesRequest(topic)


@pytest.mark.parametrize(
    "message",
    [
        "Explain the slides about normalization",
        "show me the slides about normalization and explain them",
        "show me the slides about trees, then quiz me",
        "وريني السلايدز اللي عن الـ normalization واشرحهالي",
        "What is normalization?",
        "show me slide 5",
        "show me the slides for lecture 3",
        "show me the slides about it",
        "which lecture is the exam on?",
        "المحاضرة بتاعة بكرة",
        "المحاضرة فيها كام سلايد؟",
        "Remind me to review the slides about normalization tomorrow",
        "where do I start?",
        "وريني السلايدز",
        "",
        "show me the slides about " + "trees " * 40,
    ],
)
def test_other_messages_are_not_slide_requests(message):
    assert slides_request(message) is None
