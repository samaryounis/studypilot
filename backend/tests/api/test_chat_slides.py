"""The course chat's "show me the slides about X": links to the slides that
mention it, in the order of the course, found by search and written by code.
Offline: the fake embedder, and an AI that fails the test if it's asked."""

import json

from tests.api.helpers import create_course, upload
from tests.api.test_chat import API, _send, _thread
from tests.factories.files import make_pdf, words
from tests.fakes.llm import ScriptedLLM

LECTURE_2 = [
    ("Keys", "Primary keys identify rows. " + words(45, "keys")),
    ("Overview", "Next week: normalization of tables. " + words(45, "overview")),
]
LECTURE_5 = [
    ("Joins", "A join combines two tables. " + words(45, "joins")),
    ("Normalization", "Normalization removes duplicate data. " + words(45, "redundancy")),
    ("First Normal Form", "The first step of normalization: atomic values. " + words(45, "atom")),
    ("Indexes", "An index speeds up lookups. " + words(45, "lookup")),
]


async def _course(client) -> tuple[str, str, str]:
    """A course with two files, Lecture2.pdf uploaded first."""
    course_id = await create_course(client, "Databases")
    files = [
        (await upload(client, course_id, name, make_pdf(slides))).json()["material_id"]
        for name, slides in (("Lecture2.pdf", LECTURE_2), ("Lecture5.pdf", LECTURE_5))
    ]
    client._transport.app.state.llm = ScriptedLLM()  # any AI call fails the test
    return course_id, *files


def _plain(text: str) -> str:
    return text.replace("\u2068", "").replace("\u2069", "")


def _links(message: dict) -> list[tuple]:
    return [
        (c["file_name"], c["page_start"], c["page_end"], c["snippet"]) for c in message["citations"]
    ]


async def test_the_slides_that_mention_a_topic_in_the_order_of_the_course(client):
    course_id, _, lecture5 = await _course(client)
    thread_id = await _thread(client, course_id)

    message = (await _send(client, thread_id, "Show me the slides about normalization"))[
        "assistant_message"
    ]
    assert message["status"] == "slides"
    assert _plain(message["content"]) == (
        "Here are the slides that mention “normalization”, in the order they come in the course:"
    )
    # The lecture uploaded first comes first, though its slide only mentions it.
    assert _links(message) == [
        ("Lecture2.pdf", 2, 2, "Overview"),
        ("Lecture5.pdf", 2, 3, "Normalization · First Normal Form"),  # slides 2-3: one link
    ]
    assert message["citations"][1]["viewer_url"] == f"/materials/{lecture5}?page=2"

    # Asked in Egyptian Arabic: the same slides. And the reply is kept.
    arabic = (await _send(client, thread_id, "وريني السلايدز اللي عن الـ normalization"))[
        "assistant_message"
    ]
    assert _links(arabic) == _links(message)
    saved = (await client.get(f"{API}/{thread_id}/messages")).json()
    assert [m["status"] for m in saved] == [None, "slides", None, "slides"]
    assert saved[1]["citations"] == message["citations"]


async def test_the_picked_file_only_and_topics_the_slides_dont_have(client):
    course_id, lecture2, _ = await _course(client)
    thread_id = await _thread(client, course_id)

    async def ask(content: str, material_id: str | None = None) -> dict:
        body = {"content": content, "material_id": material_id}
        response = await client.post(f"{API}/{thread_id}/messages", json=body)
        assert response.status_code == 200, response.text
        return response.json()["assistant_message"]

    picked = await ask("show me the slides about normalization", lecture2)
    assert [(c["file_name"], c["page_start"]) for c in picked["citations"]] == [("Lecture2.pdf", 2)]

    elsewhere = await ask("which slides mention join?", lecture2)  # only in Lecture5.pdf
    assert elsewhere["status"] == "slides" and elsewhere["citations"] == []
    assert _plain(elsewhere["content"]) == (
        "I couldn't find slides about “join” in the file you picked. "
        "To look in all of them, choose All files."
    )
    assert [c["page_start"] for c in (await ask("which slides mention join?"))["citations"]] == [1]

    nowhere = await ask("فين الـ photosynthesis في السلايدز؟")
    assert nowhere["citations"] == []
    assert _plain(nowhere["content"]) == (
        "I couldn't find slides about “photosynthesis” in this course's files."
    )


async def test_the_list_streams_like_any_other_reply(client):
    course_id, _, _ = await _course(client)
    thread_id = await _thread(client, course_id)
    streamed = await client.post(
        f"{API}/{thread_id}/messages/stream", json={"content": "slides about normalization"}
    )
    assert streamed.status_code == 200
    events = streamed.text.split("\n\n")
    token = next(e for e in events if e.startswith("event: token"))
    assert "Here are the slides that mention" in token
    done = next(e for e in events if e.startswith("event: done"))
    message = json.loads(done.split("data: ", 1)[1])["assistant_message"]
    assert message["status"] == "slides" and len(message["citations"]) == 2
