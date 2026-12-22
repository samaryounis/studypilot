"""Group chat summaries: import, summarize the last days, add items to the
planner or dismiss them, privacy (no phone numbers, 30-day deletion), the
daily limit, and that other people's courses stay invisible."""

import io
import zipfile
from datetime import UTC, datetime, timedelta

import pytest

from app.jobs.reminders import purge_old_chats
from tests.api.helpers import create_course
from tests.api.test_limits import _As, limited  # noqa: F401 (fixture)
from tests.api.test_planner import START, clock  # noqa: F401 (fixture)

pytestmark = pytest.mark.usefixtures("clock")  # 1 Dec 2026, 12:00 in Cairo

CHAT = """28/11/2026, 10:00 - Omar: old news nobody needs
30/11/2026, 21:00 - Dr. Ahmed: Lecture on Thursday moves to room 204
30/11/2026, 21:05 - Sara: please bring calculators tomorrow
01/12/2026, 09:30 - Dr. Ahmed: Quiz 3 on chapter 5
01/12/2026, 09:31 - +20 100 123 4567: my number is 01012345678
01/12/2026, 09:35 - Mona: <Media omitted>
"""


def at(value: str) -> datetime:
    return datetime.fromisoformat(value)


async def _import(client, course_id: str, text: str = CHAT):
    return await client.post(f"/api/v1/courses/{course_id}/chat-imports", data={"text": text})


async def test_import_summarize_and_add_to_planner(client):
    course_id = await create_course(client, "CS 311")
    empty = (await client.get(f"/api/v1/courses/{course_id}/group")).json()
    assert empty == {"chat_import": None, "summary": None, "summaries_left_today": None}

    imported = await _import(client, course_id)
    assert imported.status_code == 201
    chat = imported.json()
    assert chat["format"] == "whatsapp_android" and chat["message_count"] == 5
    assert chat["expires_at"].startswith("2026-12-31") and chat["mine"] is True

    # Two days: 30 Nov and 1 Dec. The 28 Nov message is left out.
    made = await client.post(f"/api/v1/courses/{course_id}/summaries", json={"days": 2})
    assert made.status_code == 200, made.text
    summary = made.json()
    assert summary["message_count"] == 4 and summary["days"] == 2
    assert at(summary["range_from"]) == datetime(2026, 11, 29, 22, tzinfo=UTC)  # 30 Nov, Cairo
    kinds = {i["kind"]: i for i in summary["items"]}
    assert set(kinds) == {"deadline", "action", "announcement"}
    deadline = kinds["deadline"]
    assert deadline["text"] == "Quiz 3 on chapter 5" and deadline["event_type"] == "quiz"
    assert at(deadline["due_at"]) == datetime(2026, 12, 7, 22, tzinfo=UTC)  # 8 Dec, all day
    assert deadline["all_day"] is True and deadline["confidence"] == "low"
    assert "01012345678" not in str(summary)

    # Add the quiz and the action item to my planner; dismiss the news.
    event = (await client.post(f"/api/v1/summary-items/{deadline['id']}/accept")).json()
    assert event["kind"] == "event"
    again = (await client.post(f"/api/v1/summary-items/{deadline['id']}/accept")).json()
    assert again == event  # pressing twice adds it once
    task = (await client.post(f"/api/v1/summary-items/{kinds['action']['id']}/accept")).json()
    assert task["kind"] == "task"
    news = kinds["announcement"]["id"]
    assert (await client.post(f"/api/v1/summary-items/{news}/accept")).status_code == 409
    assert (await client.post(f"/api/v1/summary-items/{news}/dismiss")).status_code == 204

    [planned] = (await client.get("/api/v1/events")).json()
    assert planned["id"] == event["id"] and planned["source"] == "summary"
    assert planned["course_id"] == course_id
    assert [r["before_minutes"] for r in planned["reminders"]] == [240]
    [todo] = (await client.get("/api/v1/tasks")).json()
    assert todo["title"] == "please bring calculators tomorrow"

    group = (await client.get(f"/api/v1/courses/{course_id}/group")).json()
    states = {i["kind"]: i["state"] for i in group["summary"]["items"]}
    assert states == {"deadline": "accepted", "action": "accepted", "announcement": "dismissed"}
    await client.post(f"/api/v1/summary-items/{news}/restore")
    group = (await client.get(f"/api/v1/courses/{course_id}/group")).json()
    assert {i["kind"]: i["state"] for i in group["summary"]["items"]}["announcement"] is None


async def test_one_day_is_the_chats_last_day(client):
    course_id = await create_course(client)
    await _import(client, course_id)
    summary = (await client.post(f"/api/v1/courses/{course_id}/summaries", json={"days": 1})).json()
    assert summary["message_count"] == 2  # 1 Dec only
    assert [i["kind"] for i in summary["items"]] == ["deadline"]


async def test_zip_upload_bad_files_and_deleting(client):
    course_id = await create_course(client)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("IMG-001.jpg", b"\xff\xd8 not a chat")
        archive.writestr("WhatsApp Chat with CS 311.txt", CHAT.encode())
    url = f"/api/v1/courses/{course_id}/chat-imports"
    zipped = await client.post(url, files={"file": ("chat.zip", buffer.getvalue())})
    assert zipped.status_code == 201 and zipped.json()["message_count"] == 5

    notes = await client.post(url, files={"file": ("notes.txt", b"my shopping list")})
    assert notes.status_code == 422 and "Export chat" in notes.json()["error"]["message"]
    assert (await client.post(url, data={"text": "  "})).status_code == 422

    # The bad file did not replace the good chat; deleting removes it.
    group = (await client.get(f"/api/v1/courses/{course_id}/group")).json()
    chat_id = group["chat_import"]["id"]
    assert (await client.delete(f"/api/v1/chat-imports/{chat_id}")).status_code == 204
    group = (await client.get(f"/api/v1/courses/{course_id}/group")).json()
    assert group["chat_import"] is None
    nothing = await client.post(f"/api/v1/courses/{course_id}/summaries", json={"days": 1})
    assert nothing.status_code == 409


async def test_chats_are_deleted_after_30_days(client, clock):  # noqa: F811
    course_id = await create_course(client)
    await _import(client, course_id)
    await client.post(f"/api/v1/courses/{course_id}/summaries", json={"days": 3})

    clock.advance(timedelta(days=29))
    assert await purge_old_chats(client._transport.app, clock) == 0
    clock.advance(timedelta(days=2))
    assert await purge_old_chats(client._transport.app, clock) == 1
    group = (await client.get(f"/api/v1/courses/{course_id}/group")).json()
    assert group["chat_import"] is None
    assert group["summary"] is not None  # the summary stays: no personal details


async def test_limit_and_other_peoples_courses(limited):  # noqa: F811
    me, friend = _As(limited, "friend@uni.edu"), _As(limited, "me@uni.edu")
    course = (await me.post("/api/v1/courses", json={"name": "CS 311"})).json()["id"]
    imported = await me.post(f"/api/v1/courses/{course}/chat-imports", data={"text": CHAT})
    assert imported.status_code == 201

    # Someone outside the course cannot see, import, summarize or decide.
    assert (await friend.get(f"/api/v1/courses/{course}/group")).status_code == 404
    url = f"/api/v1/courses/{course}/chat-imports"
    assert (await friend.post(url, data={"text": CHAT})).status_code == 404
    made = await me.post(f"/api/v1/courses/{course}/summaries", json={"days": 3})
    item = made.json()["items"][0]["id"]
    assert (await friend.post(f"/api/v1/summary-items/{item}/accept")).status_code == 404

    left = (await me.get(f"/api/v1/courses/{course}/group")).json()["summaries_left_today"]
    assert left == 9
    for _ in range(9):
        await me.post(f"/api/v1/courses/{course}/summaries", json={"days": 1})
    over = await me.post(f"/api/v1/courses/{course}/summaries", json={"days": 1})
    assert over.status_code == 429


async def test_a_quiet_group_can_be_summarized_over_a_week_or_a_month(client):
    course_id = await create_course(client)
    await _import(client, course_id)
    url = f"/api/v1/courses/{course_id}/summaries"
    week = (await client.post(url, json={"days": 7})).json()
    assert week["days"] == 7 and week["message_count"] == 5  # 28 Nov too
    assert at(week["range_from"]) == datetime(2026, 11, 24, 22, tzinfo=UTC)  # 25 Nov, Cairo
    assert (await client.post(url, json={"days": 30})).json()["message_count"] == 5
    assert (await client.post(url, json={"days": 5})).status_code == 422
