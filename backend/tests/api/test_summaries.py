"""Group chat summaries: import, summarize the last days, add items to the
planner (under the course they are about) or dismiss them, several chats
(WhatsApp and Telegram) in one summary, privacy (no phone numbers, 30-day
deletion), the daily limit, and that a student's chats and summaries are
invisible to everyone else."""

import io
import json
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
01/12/2026, 09:30 - Dr. Ahmed: CS 311 Quiz 3 on chapter 5
01/12/2026, 09:31 - +20 100 123 4567: my number is 01012345678
01/12/2026, 09:35 - Mona: <Media omitted>
"""


TELEGRAM = json.dumps(
    {
        "name": "SE Batch 2026",
        "type": "private_supergroup",
        "messages": [
            {"id": 1, "type": "service", "date": "2026-11-30T20:00:00", "action": "pin_message"},
            {
                "id": 2,
                "type": "message",
                "date": "2026-12-01T10:00:00",
                "from": "TA Mariam",
                "text": ["Networks ", {"type": "bold", "text": "quiz"}, " next week"],
            },
            {"id": 3, "type": "message", "date": "2026-12-01T10:05:00", "from": "Nour", "text": ""},
        ],
    }
)


def at(value: str) -> datetime:
    return datetime.fromisoformat(value)


IMPORTS, SUMMARIES, GROUP = "/api/v1/chat-imports", "/api/v1/summaries", "/api/v1/group"


async def _import(client, text: str = CHAT):
    return await client.post(IMPORTS, data={"text": text})


async def _upload(client, filename: str, content: str):
    return await client.post(IMPORTS, files={"file": (filename, content.encode())})


async def test_import_summarize_and_add_to_planner(client):
    course_id = await create_course(client, "CS 311")
    empty = (await client.get(GROUP)).json()
    assert empty == {"chats": [], "max_chats": 5, "summary": None, "summaries_left_today": None}

    imported = await _import(client)
    assert imported.status_code == 201
    chat = imported.json()
    assert chat["format"] == "whatsapp_android" and chat["message_count"] == 5
    assert (chat["name"], chat["app"], chat["replaced"]) == ("WhatsApp group", "whatsapp", False)
    assert chat["expires_at"].startswith("2026-12-31")

    # Two days: 30 Nov and 1 Dec. The 28 Nov message is left out.
    made = await client.post(SUMMARIES, json={"days": 2})
    assert made.status_code == 200, made.text
    summary = made.json()
    assert summary["message_count"] == 4 and summary["days"] == 2 and summary["chat_count"] == 1
    assert at(summary["range_from"]) == datetime(2026, 11, 29, 22, tzinfo=UTC)  # 30 Nov, Cairo
    kinds = {i["kind"]: i for i in summary["items"]}
    assert set(kinds) == {"deadline", "action", "announcement"}
    deadline = kinds["deadline"]
    assert deadline["text"] == "CS 311 Quiz 3 on chapter 5" and deadline["event_type"] == "quiz"
    # A batch group talks about every course: the quiz is about this one.
    assert deadline["course_id"] == course_id and deadline["course_name"] == "CS 311"
    assert kinds["action"]["course_id"] is None  # names no course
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

    group = (await client.get(GROUP)).json()
    states = {i["kind"]: i["state"] for i in group["summary"]["items"]}
    assert states == {"deadline": "accepted", "action": "accepted", "announcement": "dismissed"}
    await client.post(f"/api/v1/summary-items/{news}/restore")
    group = (await client.get(GROUP)).json()
    assert {i["kind"]: i["state"] for i in group["summary"]["items"]}["announcement"] is None


async def test_one_day_is_the_chats_last_day(client):
    await create_course(client)
    await _import(client)
    summary = (await client.post(SUMMARIES, json={"days": 1})).json()
    assert summary["message_count"] == 2  # 1 Dec only
    assert [i["kind"] for i in summary["items"]] == ["deadline"]


async def test_zip_upload_bad_files_and_deleting(client):
    await create_course(client)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("IMG-001.jpg", b"\xff\xd8 not a chat")
        archive.writestr("_chat.txt", CHAT.encode())
    url = IMPORTS
    named = "WhatsApp Chat - CS 311.zip"
    zipped = await client.post(url, files={"file": (named, buffer.getvalue())})
    assert zipped.status_code == 201 and zipped.json()["message_count"] == 5
    assert zipped.json()["name"] == "CS 311"

    notes = await client.post(url, files={"file": ("notes.txt", b"my shopping list")})
    assert notes.status_code == 422 and "Export chat" in notes.json()["error"]["message"]
    assert (await client.post(url, data={"text": "  "})).status_code == 422

    # The bad file did not replace the good chat; deleting removes it.
    group = (await client.get(GROUP)).json()
    chat_id = group["chats"][0]["id"]
    assert (await client.delete(f"/api/v1/chat-imports/{chat_id}")).status_code == 204
    group = (await client.get(GROUP)).json()
    assert group["chats"] == []
    nothing = await client.post(SUMMARIES, json={"days": 1})
    assert nothing.status_code == 409


async def test_chats_are_deleted_after_30_days(client, clock):  # noqa: F811
    await create_course(client)
    await _import(client)
    await client.post(SUMMARIES, json={"days": 3})

    clock.advance(timedelta(days=29))
    assert await purge_old_chats(client._transport.app, clock) == 0
    clock.advance(timedelta(days=2))
    assert await purge_old_chats(client._transport.app, clock) == 1
    group = (await client.get(GROUP)).json()
    assert group["chats"] == []
    assert group["summary"] is not None  # the summary stays: no personal details


async def test_limit_and_other_peoples_courses(limited):  # noqa: F811
    me, friend = _As(limited, "friend@uni.edu"), _As(limited, "me@uni.edu")
    imported = await me.post(IMPORTS, data={"text": CHAT})
    assert imported.status_code == 201

    # My chat and summary are mine: my friend sees neither, nor my items.
    made = await me.post(SUMMARIES, json={"days": 3})
    item = made.json()["items"][0]["id"]
    theirs = (await friend.get(GROUP)).json()
    assert theirs["chats"] == [] and theirs["summary"] is None
    assert (await friend.post(SUMMARIES, json={"days": 3})).status_code == 409
    assert (await friend.post(f"/api/v1/summary-items/{item}/accept")).status_code == 404
    chat_id = imported.json()["id"]
    gone = await friend.client.delete(f"{IMPORTS}/{chat_id}", headers=friend.headers)
    assert gone.status_code == 404

    left = (await me.get(GROUP)).json()["summaries_left_today"]
    assert left == 9
    for _ in range(9):
        await me.post(SUMMARIES, json={"days": 1})
    over = await me.post(SUMMARIES, json={"days": 1})
    assert over.status_code == 429


async def test_a_quiet_group_can_be_summarized_over_a_week_or_a_month(client):
    await create_course(client)
    await _import(client)
    url = SUMMARIES
    week = (await client.post(url, json={"days": 7})).json()
    assert week["days"] == 7 and week["message_count"] == 5  # 28 Nov too
    assert at(week["range_from"]) == datetime(2026, 11, 24, 22, tzinfo=UTC)  # 25 Nov, Cairo
    assert (await client.post(url, json={"days": 30})).json()["message_count"] == 5
    assert (await client.post(url, json={"days": 5})).status_code == 422


async def test_whatsapp_and_telegram_together(client):
    await create_course(client, "CS 311")
    whatsapp = (await _upload(client, "WhatsApp Chat with SE Batch.txt", CHAT)).json()
    telegram = (await _upload(client, "result.json", TELEGRAM)).json()
    assert (whatsapp["name"], whatsapp["app"]) == ("SE Batch", "whatsapp")
    assert (telegram["name"], telegram["app"]) == ("SE Batch 2026", "telegram")
    assert whatsapp["replaced"] is False and telegram["replaced"] is False
    group = (await client.get(GROUP)).json()
    assert [c["name"] for c in group["chats"]] == ["SE Batch 2026", "SE Batch"]  # newest first

    # One summary reads both chats over the same day (1 Dec).
    summary = (await client.post(SUMMARIES, json={"days": 1})).json()
    assert summary["chat_count"] == 2 and summary["message_count"] == 3
    titles = sorted(i["text"] for i in summary["items"] if i["kind"] == "deadline")
    assert titles == ["CS 311 Quiz 3 on chapter 5", "Networks quiz next week"]

    # A newer WhatsApp export of the same group replaces it, and keeps its
    # name though "_chat.txt" says nothing.
    newer = CHAT + "01/12/2026, 11:00 - Sara: the quiz is open book\n"
    again = (await _upload(client, "_chat.txt", newer)).json()
    assert again["replaced"] is True and again["name"] == "SE Batch"
    assert again["message_count"] == 6
    # So does a Telegram export of the same group over other days.
    later = TELEGRAM.replace("2026-12-01T10:00:00", "2026-12-01T11:30:00")
    assert (await _upload(client, "result.json", later)).json()["replaced"] is True
    group = (await client.get(GROUP)).json()
    assert sorted(c["name"] for c in group["chats"]) == ["SE Batch", "SE Batch 2026"]

    # Up to 5 chats: a sixth group needs one deleted first, but a newer
    # export of a group already there still comes in.
    for n in range(3):
        made = await _import(client, f"01/12/2026, 08:0{n} - Rep {n}: section {n} moved\n")
        assert made.status_code == 201 and made.json()["replaced"] is False
    sixth = await _import(client, "01/12/2026, 08:09 - Rep 9: hello\n")
    assert sixth.status_code == 422 and "up to 5" in sixth.json()["error"]["message"]
    assert (await _upload(client, "result.json", TELEGRAM)).status_code == 201
    assert len((await client.get(GROUP)).json()["chats"]) == 5


async def test_pasted_telegram_messages_then_the_export_replaces_them(client):
    pasted = await _import(
        client,
        "[12/1/26 9:30 AM] Dr. Ahmed: Networks quiz on Sunday\n"
        "[12/1/26 9:31 AM] Sara: which chapters?\n"
        "[12/1/26 9:40 AM] Rep:\nForwarded from Dr. Hany\nLab moved to room 204\n",
    )
    chat = pasted.json()
    assert (chat["app"], chat["name"], chat["message_count"]) == ("telegram", "Telegram group", 3)

    # The full export arrives the next day: the same messages, with seconds.
    def message(when: str, author: str, text: str, **extra) -> dict:
        return {"type": "message", "date": when, "from": author, "text": text, **extra}

    export = {
        "name": "SE Batch",
        "messages": [
            message("2026-12-01T09:30:41", "Dr. Ahmed", "Networks quiz on Sunday"),
            message("2026-12-01T09:31:05", "Sara", "which chapters?"),
            message(
                "2026-12-01T09:40:10", "Rep", "Lab moved to room 204", forwarded_from="Dr. Hany"
            ),
        ],
    }
    again = (await _upload(client, "result.json", json.dumps(export))).json()
    assert again["replaced"] is True and again["name"] == "SE Batch"
    assert [c["name"] for c in (await client.get(GROUP)).json()["chats"]] == ["SE Batch"]
