"""Saved conversations: messages stay until the student deletes the thread,
and the tutor sees the earlier messages."""

from tests.api.helpers import create_course, upload
from tests.api.test_ask import SLIDES
from tests.api.test_auth import auth_client, bearer  # noqa: F401  (fixture)
from tests.factories.files import make_pdf
from tests.fakes.llm import ScriptedLLM
from tests.fakes.tokens import make_token

API = "/api/v1/chat/threads"


async def _thread(client, course_id: str) -> str:
    response = await client.post(API, json={"course_id": course_id})
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def _send(client, thread_id: str, content: str) -> dict:
    response = await client.post(f"{API}/{thread_id}/messages", json={"content": content})
    assert response.status_code == 200, response.text
    return response.json()


async def test_messages_are_saved_and_come_back_in_order(client):
    course_id = await create_course(client)
    await upload(client, course_id, "Lecture3.pdf", make_pdf(SLIDES))
    thread_id = await _thread(client, course_id)

    first = await _send(client, thread_id, "hi")
    assert first["assistant_message"]["status"] == "chat"
    second = await _send(client, thread_id, "What is 3NF?")
    assert second["assistant_message"]["status"] == "answered"
    assert second["assistant_message"]["citations"][0]["file_name"] == "Lecture3.pdf"
    assert second["thread"]["title"] == "hi"  # named after the first message

    # Leaving the page and coming back: everything is still there.
    messages = (await client.get(f"{API}/{thread_id}/messages")).json()
    assert [(m["role"], m["content"][:12]) for m in messages] == [
        ("user", "hi"),
        ("assistant", first["assistant_message"]["content"][:12]),
        ("user", "What is 3NF?"),
        ("assistant", second["assistant_message"]["content"][:12]),
    ]
    assert messages[3]["citations"] == second["assistant_message"]["citations"]

    threads = (await client.get(API, params={"course_id": course_id})).json()
    assert [t["id"] for t in threads] == [thread_id]


async def test_the_tutor_sees_earlier_messages(client):
    course_id = await create_course(client)
    await upload(client, course_id, "Lecture3.pdf", make_pdf(SLIDES))
    thread_id = await _thread(client, course_id)
    await _send(client, thread_id, "What is 3NF?")

    llm = ScriptedLLM(
        {"question": "Explain 3NF more simply"},
        {"status": "answered", "answer": "No transitive dependency [S1].", "used_sources": ["S1"]},
    )
    client._transport.app.state.llm = llm
    await _send(client, thread_id, "explain it more simply")
    rewrite_prompt = llm.calls[0][1]["content"]
    assert "Student: What is 3NF?" in rewrite_prompt
    assert "EARLIER CONVERSATION" in llm.calls[1][1]["content"]


async def test_a_failed_answer_saves_nothing(client):
    course_id = await create_course(client)
    await upload(client, course_id, "Lecture3.pdf", make_pdf(SLIDES))
    thread_id = await _thread(client, course_id)
    client._transport.app.state.llm = ScriptedLLM({"bad": 1}, {"bad": 2})
    response = await client.post(f"{API}/{thread_id}/messages", json={"content": "What is 3NF?"})
    assert response.status_code == 503
    assert (await client.get(f"{API}/{thread_id}/messages")).json() == []


async def test_deleting_a_thread_removes_it_and_its_messages(client):
    course_id = await create_course(client)
    thread_id = await _thread(client, course_id)
    await _send(client, thread_id, "hi")
    assert (await client.delete(f"{API}/{thread_id}")).status_code == 204
    assert (await client.get(API, params={"course_id": course_id})).json() == []
    assert (await client.get(f"{API}/{thread_id}/messages")).status_code == 404
    assert (await client.delete(f"{API}/{thread_id}")).status_code == 404


async def test_threads_are_private(auth_client):  # noqa: F811
    mine = bearer(make_token(email="me@uni.edu"))
    theirs = bearer(make_token(email="friend@uni.edu"))
    course = await auth_client.post("/api/v1/courses", json={"name": "Mine"}, headers=mine)
    created = await auth_client.post(API, json={"course_id": course.json()["id"]}, headers=mine)
    thread_id = created.json()["id"]

    assert (await auth_client.get(f"{API}/{thread_id}/messages", headers=theirs)).status_code == 404
    send = await auth_client.post(
        f"{API}/{thread_id}/messages", json={"content": "hi"}, headers=theirs
    )
    assert send.status_code == 404
    assert (await auth_client.delete(f"{API}/{thread_id}", headers=theirs)).status_code == 404
    listed = await auth_client.get(API, params={"course_id": course.json()["id"]}, headers=theirs)
    assert listed.status_code == 404  # not a member of that course
