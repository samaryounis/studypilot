"""The streamed chat reply: text pieces while the answer is written, then the
saved messages. Same rules as the plain endpoint: saved only when it worked."""

import json

from tests.api.helpers import create_course, upload
from tests.api.test_ask import SLIDES
from tests.api.test_auth import auth_client, bearer  # noqa: F401  (fixture)
from tests.factories.files import make_pdf
from tests.fakes.llm import ScriptedLLM, StreamingScriptedLLM
from tests.fakes.tokens import make_token

API = "/api/v1/chat/threads"


def _events(body: str) -> list[tuple[str, dict]]:
    out = []
    for block in body.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        out.append((lines["event"], json.loads(lines["data"])))
    return out


async def _course_thread(client) -> str:
    course_id = await create_course(client)
    await upload(client, course_id, "Lecture3.pdf", make_pdf(SLIDES))
    response = await client.post(API, json={"course_id": course_id})
    return response.json()["id"]


async def _stream(client, thread_id: str, content: str) -> list[tuple[str, dict]]:
    response = await client.post(f"{API}/{thread_id}/messages/stream", json={"content": content})
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    return _events(response.text)


async def test_the_reply_arrives_in_pieces_then_is_saved(client):
    thread_id = await _course_thread(client)
    events = await _stream(client, thread_id, "What is 3NF?")

    names = [name for name, _ in events]
    assert names.count("token") > 1
    assert names[-1] == "done"
    shown = "".join(data["text"] for name, data in events if name == "token")
    done = events[-1][1]
    assert done["assistant_message"]["status"] == "answered"
    # The preview is the answer as written; the saved one is the checked answer.
    assert done["assistant_message"]["content"].startswith(shown.split(" [")[0][:20])
    assert done["assistant_message"]["citations"][0]["file_name"] == "Lecture3.pdf"

    saved = (await client.get(f"{API}/{thread_id}/messages")).json()
    assert [m["id"] for m in saved] == [
        done["user_message"]["id"],
        done["assistant_message"]["id"],
    ]


async def test_small_talk_comes_whole(client):
    thread_id = await _course_thread(client)
    events = await _stream(client, thread_id, "hi")
    assert [name for name, _ in events] == ["done"]
    assert events[0][1]["assistant_message"]["status"] == "chat"


async def test_a_retried_answer_resets_the_text(client):
    thread_id = await _course_thread(client)
    client._transport.app.state.llm = StreamingScriptedLLM(
        {"status": "answered", "answer": "Made up, no citation.", "used_sources": []},
        {"status": "answered", "answer": "No transitive dependency [S1].", "used_sources": ["S1"]},
    )
    events = await _stream(client, thread_id, "What is 3NF?")

    names = [name for name, _ in events]
    assert "reset" in names
    after_reset = names[names.index("reset") + 1 :]
    shown = "".join(d["text"] for n, d in events[names.index("reset") :] if n == "token")
    assert after_reset[-1] == "done"
    assert shown == "No transitive dependency [S1]."
    assert events[-1][1]["assistant_message"]["content"].startswith("No transitive dependency")


async def test_a_failed_answer_reports_an_error_and_saves_nothing(client):
    thread_id = await _course_thread(client)
    client._transport.app.state.llm = ScriptedLLM({"bad": 1}, {"bad": 2})
    events = await _stream(client, thread_id, "What is 3NF?")

    assert events[-1][0] == "error"
    assert events[-1][1]["code"] == "ai_unavailable"
    assert (await client.get(f"{API}/{thread_id}/messages")).json() == []


async def test_someone_elses_thread_is_a_plain_404(auth_client):  # noqa: F811
    mine = bearer(make_token(email="me@uni.edu"))
    theirs = bearer(make_token(email="friend@uni.edu"))
    course = await auth_client.post("/api/v1/courses", json={"name": "Mine"}, headers=mine)
    created = await auth_client.post(API, json={"course_id": course.json()["id"]}, headers=mine)

    response = await auth_client.post(
        f"{API}/{created.json()['id']}/messages/stream", json={"content": "hi"}, headers=theirs
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
