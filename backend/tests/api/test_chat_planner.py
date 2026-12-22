"""The chat's planner side: "What's due?" and "remind me to ..." (offline,
with the fake AI)."""

from datetime import timedelta

import pytest

from tests.api.helpers import create_course
from tests.api.test_chat import API, _send, _thread
from tests.api.test_planner import START, clock, iso  # noqa: F401 (fixture)

pytestmark = pytest.mark.usefixtures("clock")  # frozen at START


async def test_whats_due_lists_events_and_tasks(client):
    course_id = await create_course(client, "CS 311")
    thread_id = await _thread(client, course_id)

    empty = await _send(client, thread_id, "What's due?")
    assert empty["assistant_message"]["status"] == "planner"
    assert "Nothing coming up" in empty["assistant_message"]["content"]

    await client.post(
        "/api/v1/events",
        json={
            "title": "Quiz 2",
            "type": "quiz",
            "starts_at": iso(START + timedelta(days=2)),
            "course_id": course_id,
            "reminders": [],
        },
    )
    for title in ("Solve sheet 2", "Email the TA"):
        due = iso(START - timedelta(days=1)) if title == "Solve sheet 2" else None
        await client.post(
            "/api/v1/tasks",
            json={"title": title, "due_at": due, "all_day": False, "reminders": []},
        )
    sent = await _send(client, thread_id, "What's due?")
    reply = sent["assistant_message"]["content"].replace("\u2068", "").replace("\u2069", "")
    assert "📝 Quiz 2 · CS 311 — In 2 days" in reply
    assert "Solve sheet 2 — due **Overdue**" in reply
    assert "- Email the TA" in reply


async def test_remind_me_adds_a_task_with_a_reminder(client):
    course_id = await create_course(client, "CS 311")
    thread_id = await _thread(client, course_id)

    sent = await _send(client, thread_id, "Remind me to revise recursion tomorrow at 8")
    message = sent["assistant_message"]
    assert message["status"] == "planner"
    assert message["content"].startswith("Added to your planner:")
    [action] = message["actions"]
    assert action["kind"] == "task" and action["title"] == "Revise recursion"
    assert action["reminder"] is True

    [task] = (await client.get("/api/v1/tasks")).json()
    assert task["id"] == action["id"] and task["source"] == "chat"
    assert task["course_id"] == course_id
    assert task["due_at"].startswith("2026-12-02T18:00")  # 20:00 in Cairo
    assert [r["before_minutes"] for r in task["reminders"]] == [0]

    # Coming back to the conversation, the reply still has its action.
    messages = (await client.get(f"{API}/{thread_id}/messages")).json()
    assert messages[-1]["actions"] == message["actions"]


async def test_add_a_quiz_and_study_questions_still_go_to_the_tutor(client):
    course_id = await create_course(client, "CS 311")
    thread_id = await _thread(client, course_id)

    added = (await _send(client, thread_id, "add a quiz on Thursday"))["assistant_message"]
    assert added["actions"][0]["kind"] == "event"
    [event] = (await client.get("/api/v1/events")).json()
    assert event["type"] == "quiz" and event["all_day"] is True

    tutor = (await _send(client, thread_id, "hi"))["assistant_message"]
    assert tutor["status"] == "chat" and tutor["actions"] == []
