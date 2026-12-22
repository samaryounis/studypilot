"""Events, tasks, reminders and the notification bell."""

from datetime import UTC, datetime, timedelta

import pytest

from app.api.deps import get_clock
from app.core.clock import FrozenClock
from app.jobs.reminders import send_due_reminders
from tests.api.helpers import create_course
from tests.api.test_limits import _As, limited  # noqa: F401 (fixture)

START = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)  # Tue, 12:00 in Cairo
HOUR, DAY = 60, 24 * 60


@pytest.fixture
def clock(client) -> FrozenClock:
    frozen = FrozenClock(START)
    client._transport.app.dependency_overrides[get_clock] = lambda: frozen
    return frozen


def iso(dt: datetime) -> str:
    return dt.isoformat()


async def send(client, clock) -> int:
    return await send_due_reminders(client._transport.app, clock)


async def test_events_with_reminders(client, clock):
    course_id = await create_course(client, "CS 311")
    quiz_at = START + timedelta(days=2)
    created = await client.post(
        "/api/v1/events",
        json={
            "title": "  Quiz 2  ",
            "type": "quiz",
            "starts_at": iso(quiz_at),
            "course_id": course_id,
            "reminders": [
                {"before_minutes": DAY},
                {"before_minutes": HOUR},
                {"before_minutes": 5 * DAY},  # already passed: dropped
            ],
        },
    )
    assert created.status_code == 201, created.text
    event = created.json()
    assert event["title"] == "Quiz 2" and event["course_name"] == "CS 311"
    assert [r["before_minutes"] for r in event["reminders"]] == [DAY, HOUR]
    assert event["done"] is False and event["source"] == "manual"

    personal = await client.post(
        "/api/v1/events",
        json={"title": "Dentist", "type": "other", "starts_at": iso(START + timedelta(days=9))},
    )
    assert personal.json()["course_id"] is None

    titles = [e["title"] for e in (await client.get("/api/v1/events")).json()]
    assert titles == ["Quiz 2", "Dentist"]  # by date
    week = {"from": iso(START), "to": iso(START + timedelta(days=7))}
    assert [e["title"] for e in (await client.get("/api/v1/events", params=week)).json()] == [
        "Quiz 2"
    ]
    by_course = (await client.get("/api/v1/events", params={"course_id": course_id})).json()
    assert [e["title"] for e in by_course] == ["Quiz 2"]

    done = await client.post(f"/api/v1/events/{event['id']}/done", json={"done": True})
    assert done.json()["done"] is True
    assert [e["title"] for e in (await client.get("/api/v1/events")).json()] == ["Dentist"]
    everything = (await client.get("/api/v1/events", params={"include_done": True})).json()
    assert len(everything) == 2

    assert (await client.delete(f"/api/v1/events/{event['id']}")).status_code == 204
    assert (await client.delete(f"/api/v1/events/{event['id']}")).status_code == 404


async def test_moving_an_event_moves_its_reminders(client, clock):
    quiz_at = START + timedelta(days=2)
    fixed = START + timedelta(hours=5)
    event = (
        await client.post(
            "/api/v1/events",
            json={
                "title": "Midterm",
                "type": "exam",
                "starts_at": iso(quiz_at),
                "reminders": [{"before_minutes": DAY}, {"at": iso(fixed)}],
            },
        )
    ).json()
    later = quiz_at + timedelta(days=3)
    moved = await client.patch(
        f"/api/v1/events/{event['id']}", json={"starts_at": iso(later), "notes": "Hall B"}
    )
    body = moved.json()
    assert body["notes"] == "Hall B" and body["title"] == "Midterm"
    times = sorted(datetime.fromisoformat(r["remind_at"]) for r in body["reminders"])
    assert times == [fixed, later - timedelta(days=1)]  # the fixed one stays put


async def test_tasks(client, clock):
    def make(title, due=None, **extra):
        body = {"title": title, **extra}
        if due:
            body["due_at"] = iso(due)
        return client.post("/api/v1/tasks", json=body)

    undated = (await make("Read chapter 3")).json()
    soon = (await make("Solve sheet 2", START + timedelta(days=1))).json()
    later = (
        await make("Send project", START + timedelta(days=4), reminders=[{"before_minutes": DAY}])
    ).json()
    assert [t["title"] for t in (await client.get("/api/v1/tasks")).json()] == [
        "Solve sheet 2",
        "Send project",
        "Read chapter 3",  # undated last
    ]

    ticked = await client.post(
        "/api/v1/tasks/done", json={"ids": [soon["id"], undated["id"]], "done": True}
    )
    assert ticked.json() == {"changed": 2}
    assert [t["title"] for t in (await client.get("/api/v1/tasks")).json()] == ["Send project"]
    done = (await client.get("/api/v1/tasks", params={"status": "done"})).json()
    assert {t["title"] for t in done} == {"Solve sheet 2", "Read chapter 3"}
    again = await client.post("/api/v1/tasks/done", json={"ids": [soon["id"]], "done": False})
    assert again.json() == {"changed": 1}
    # "all": open ones first, then done ones, the last finished first.
    clock.advance(timedelta(minutes=5))
    await client.post("/api/v1/tasks/done", json={"ids": [later["id"]], "done": True})
    everything = (await client.get("/api/v1/tasks", params={"status": "all"})).json()
    assert [(t["title"], t["done"]) for t in everything] == [
        ("Solve sheet 2", False),
        ("Send project", True),
        ("Read chapter 3", True),
    ]
    await client.post("/api/v1/tasks/done", json={"ids": [later["id"]], "done": False})

    # Taking the due date away takes the "before" reminders with it.
    cleared = await client.patch(f"/api/v1/tasks/{later['id']}", json={"due_at": None})
    assert cleared.json()["due_at"] is None and cleared.json()["reminders"] == []
    assert (await client.delete(f"/api/v1/tasks/{later['id']}")).status_code == 204


async def test_adding_and_removing_reminders(client, clock):
    task = (await client.post("/api/v1/tasks", json={"title": "Revise"})).json()
    url = "/api/v1/reminders"
    undated = await client.post(url, json={"task_id": task["id"], "before_minutes": HOUR})
    assert undated.status_code == 422  # nothing to be "before"
    past = await client.post(
        url, json={"task_id": task["id"], "at": iso(START - timedelta(hours=1))}
    )
    assert past.status_code == 422
    both = {"task_id": task["id"], "before_minutes": 5, "at": iso(START + timedelta(hours=1))}
    assert (await client.post(url, json=both)).status_code == 422

    made = []
    for h in range(1, 6):
        r = await client.post(
            url, json={"task_id": task["id"], "at": iso(START + timedelta(hours=h))}
        )
        assert r.status_code == 201, r.text
        made.append(r.json()["id"])
    sixth = await client.post(
        url, json={"task_id": task["id"], "at": iso(START + timedelta(hours=9))}
    )
    assert sixth.status_code == 422
    assert (await client.delete(f"{url}/{made[0]}")).status_code == 204
    assert len((await client.get("/api/v1/tasks")).json()[0]["reminders"]) == 4


async def test_due_reminders_reach_the_bell(client, clock):
    quiz_at = START + timedelta(days=1, hours=2)  # Wed 14:00 in Cairo
    await client.post(
        "/api/v1/events",
        json={
            "title": "Quiz 3",
            "type": "quiz",
            "starts_at": iso(quiz_at),
            "reminders": [{"before_minutes": HOUR}],
        },
    )
    done_task = (
        await client.post(
            "/api/v1/tasks",
            json={
                "title": "Old thing",
                "due_at": iso(START + timedelta(hours=3)),
                "reminders": [{"before_minutes": HOUR}],
            },
        )
    ).json()
    await client.post("/api/v1/tasks/done", json={"ids": [done_task["id"]], "done": True})

    assert await send(client, clock) == 0  # nothing due yet
    clock.advance(timedelta(days=1, hours=1))  # an hour before the quiz
    assert await send(client, clock) == 1  # the done task stays quiet
    assert await send(client, clock) == 0  # never twice

    assert (await client.get("/api/v1/notifications/count")).json() == {"unread": 1}
    [note] = (await client.get("/api/v1/notifications")).json()
    assert note["title"] == "Quiz: Quiz 3"
    assert note["body"] == "Today at 2:00 PM"
    assert note["kind"] == "reminder" and note["read"] is False

    assert (await client.post(f"/api/v1/notifications/{note['id']}/read")).status_code == 204
    assert (await client.get("/api/v1/notifications/count")).json() == {"unread": 0}
    assert (await client.get("/api/v1/notifications", params={"unread_only": True})).json() == []
    assert (await client.post("/api/v1/notifications/read-all")).status_code == 204
    missing = "/api/v1/notifications/00000000-0000-0000-0000-000000000000/read"
    assert (await client.post(missing)).status_code == 404


async def test_bad_input(client, clock):
    url = "/api/v1/events"
    base = {"title": "X", "type": "quiz", "starts_at": iso(START)}
    assert (await client.post(url, json={**base, "type": "party"})).status_code == 422
    assert (
        await client.post(url, json={**base, "starts_at": "2026-12-01T10:00:00"})
    ).status_code == 422
    assert (await client.post(url, json={**base, "title": "   "})).status_code == 422
    six = [{"before_minutes": i} for i in range(6)]
    assert (await client.post(url, json={**base, "reminders": six})).status_code == 422


async def test_each_student_sees_only_their_own(limited):  # noqa: F811
    me, friend = _As(limited, "me@uni.edu"), _As(limited, "friend@uni.edu")
    course_id = (await me.post("/api/v1/courses", json={"name": "Mine"})).json()["id"]
    when = (datetime.now(UTC) + timedelta(days=2)).isoformat()
    event = (
        await me.post(
            "/api/v1/events",
            json={"title": "Quiz", "type": "quiz", "starts_at": when, "course_id": course_id},
        )
    ).json()
    task = (await me.post("/api/v1/tasks", json={"title": "Mine"})).json()

    assert (await friend.get("/api/v1/events")).json() == []
    assert (await friend.get("/api/v1/tasks")).json() == []
    assert (
        await friend.post(f"/api/v1/events/{event['id']}/done", json={"done": True})
    ).status_code == 404
    ticked = await friend.post("/api/v1/tasks/done", json={"ids": [task["id"]], "done": True})
    assert ticked.json() == {"changed": 0}
    reminder = await friend.post(
        "/api/v1/reminders", json={"event_id": event["id"], "before_minutes": 5}
    )
    assert reminder.status_code == 404
    # Nor can they file an event under a course they are not in.
    theirs = await friend.post(
        "/api/v1/events",
        json={"title": "Sneaky", "type": "quiz", "starts_at": when, "course_id": course_id},
    )
    assert theirs.status_code == 404
