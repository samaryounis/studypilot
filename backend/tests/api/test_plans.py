"""Study plans (F15): a day-by-day plan until an exam, made by code from the
course's roadmap and the student's mastery. Ticked items stay when the plan
is made again; one active plan per course; each student sees only hers."""

import uuid
from datetime import UTC, date, datetime, timedelta

import pytest

from app.api.deps import get_clock
from app.core.clock import FrozenClock
from tests.api.helpers import create_course
from tests.api.test_past_papers import _As, people  # noqa: F401  (people: the fixture)
from tests.api.test_roadmap import _course_with_file, _roadmap

PLANS = "/api/v1/study-plans"
START = datetime(2027, 1, 4, 8, 0, tzinfo=UTC)  # Monday, 10:00 in Cairo
TODAY = date(2027, 1, 4)
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
WEEK = dict.fromkeys(DAYS, 60)
NO_TIME = "Give at least one day of the week some study time."


def _freeze(client) -> FrozenClock:
    frozen = FrozenClock(START)
    client._transport.app.dependency_overrides[get_clock] = lambda: frozen
    return frozen


@pytest.fixture
def clock(client) -> FrozenClock:
    return _freeze(client)


def _on(days: int) -> str:
    return str(TODAY + timedelta(days=days))


async def _course(client):
    course_id, _ = await _course_with_file(client)
    return course_id, (await _roadmap(client, course_id))["topics"]


async def _create(client, course_id, **body):
    return await client.post(
        PLANS, json={"course_id": course_id, "minutes_by_weekday": WEEK} | body
    )


async def _active(client, course_id):
    response = await client.get(f"{PLANS}/active", params={"course_id": course_id})
    assert response.status_code == 200, response.text
    return response.json()


def _items(plan) -> list[dict]:
    return [item for day in plan["days"] for item in day["items"]]


def _message(response) -> str:
    return response.json()["error"]["message"]


async def test_a_plan_until_the_exam_follows_the_roadmap(client, clock):
    course_id, topics = await _course(client)
    assert await _active(client, course_id) is None

    created = await _create(client, course_id, exam_date=_on(10))
    assert created.status_code == 201, created.text
    plan = created.json()
    assert plan["today"] == _on(0) and plan["days_left"] == 10
    assert plan["overview_text"].startswith("10 days until your exam on Thu, Jan 14.")
    assert not plan["overloaded"] and plan["coverage_pct"] == 100
    assert plan["minutes_by_weekday"] == WEEK

    days = [day["date"] for day in plan["days"]]
    assert days == sorted(days) and days[0] == _on(0) and days[-1] == _on(9)
    assert all(0 < day["minutes"] <= 60 and day["done_minutes"] == 0 for day in plan["days"])
    items = _items(plan)
    learn = [i for i in items if i["type"] == "learn"]
    assert list(dict.fromkeys(i["topic_id"] for i in learn)) == [t["id"] for t in topics]
    first = topics[0]
    assert learn[0]["title"] == first["name"] and learn[0]["material_id"] == first["material_id"]
    assert (learn[0]["page_from"], learn[0]["page_to"]) == (first["page_from"], first["page_to"])

    (mock,) = [i for i in items if i["type"] == "mock_exam"]
    assert mock["title"] == "Mock exam" and mock["topic_id"] is None and mock["date"] == _on(8)
    final = [i for i in items if i["final"]]
    assert final and all(i["type"] == "review" and i["date"] == _on(9) for i in final)
    assert not any(i["final"] for i in items if i["date"] < mock["date"])
    assert plan["total_minutes"] == sum(i["minutes"] for i in items)
    assert plan["done_minutes"] == plan["behind_items"] == 0

    assert (await _active(client, course_id))["id"] == plan["id"]


async def test_a_topic_studied_over_several_days_is_numbered(client, clock):
    course_id, topics = await _course(client)
    plan = (await _create(client, course_id, exam_date=_on(30), minutes_by_weekday={"mon": 3,
            "tue": 3, "wed": 3, "thu": 3, "fri": 3, "sat": 3, "sun": 3})).json()  # fmt: skip
    sittings = [
        i for i in _items(plan) if i["topic_id"] == topics[0]["id"] and i["type"] == "learn"
    ]
    assert len(sittings) > 1
    assert [(i["part"], i["parts"]) for i in sittings] == [
        (n, len(sittings)) for n in range(1, len(sittings) + 1)
    ]
    ticked = await client.patch(f"{PLANS}/items/{sittings[1]['id']}", json={"done": True})
    assert ticked.json()["part"] == 2 and ticked.json()["parts"] == len(sittings)


async def test_ticked_items_stay_when_the_plan_is_made_again(client, clock):
    course_id, _ = await _course(client)
    short_days = dict.fromkeys(DAYS, 20)  # the topics take several days
    plan = (
        await _create(client, course_id, exam_date=_on(10), minutes_by_weekday=short_days)
    ).json()
    items = _items(plan)
    first = items[0]
    ticked = await client.patch(f"{PLANS}/items/{first['id']}", json={"done": True})
    assert ticked.status_code == 200, ticked.text
    assert ticked.json()["done"] is True

    later = next(i for i in items if i["date"] > _on(0) and i["type"] == "learn")
    moved = await client.patch(f"{PLANS}/items/{later['id']}", json={"date": _on(0)})
    assert moved.status_code == 200 and moved.json()["date"] == _on(0)
    today = (await _active(client, course_id))["days"][0]
    assert today["items"][-1]["id"] == later["id"]  # after the day's other items
    assert today["done_minutes"] == first["minutes"]
    for day in (-1, 10):
        refused = await client.patch(f"{PLANS}/items/{later['id']}", json={"date": _on(day)})
        assert refused.status_code == 422
        assert _message(refused) == "Pick a day from today to Wed, Jan 13."

    clock.advance(timedelta(days=2))  # two days without ticking anything else
    behind = await _active(client, course_id)
    assert behind["today"] == _on(2) and behind["days_left"] == 8 and behind["behind_items"] > 0
    late = [i for i in _items(behind) if not i["done"] and i["date"] < _on(2)]
    assert behind["behind_items"] == len(late)
    assert behind["behind_minutes"] == sum(i["minutes"] for i in late)

    made = await client.post(f"{PLANS}/{plan['id']}/regenerate", json={})
    assert made.status_code == 200, made.text
    again = made.json()
    assert again["id"] == plan["id"] and again["behind_items"] == 0
    assert [i["id"] for i in _items(again) if i["done"]] == [first["id"]]
    assert all(i["date"] >= _on(2) for i in _items(again) if not i["done"])
    assert again["overview_text"].startswith("8 days until your exam on Thu, Jan 14.")
    assert again["done_minutes"] == first["minutes"]

    # "Skip today": plan from tomorrow; then fewer days in the week.
    skipped = await client.post(f"{PLANS}/{plan['id']}/regenerate", json={"from_date": _on(3)})
    assert all(i["date"] >= _on(3) for i in _items(skipped.json()) if not i["done"])
    saturdays = await client.post(
        f"{PLANS}/{plan['id']}/regenerate", json={"minutes_by_weekday": {"sat": 45}}
    )
    assert saturdays.status_code == 200, saturdays.text
    weekly = saturdays.json()
    assert weekly["minutes_by_weekday"] == dict.fromkeys(DAYS, 0) | {"sat": 45}
    assert {i["date"] for i in _items(weekly) if not i["done"]} == {"2027-01-09"}
    assert sum(i["minutes"] for i in _items(weekly) if not i["done"]) <= 45

    for body, message in (
        ({"from_date": _on(1)}, "Pick today or a later day to plan from."),
        ({"from_date": _on(10)}, "Pick a day before the exam on Thu, Jan 14."),
        ({"minutes_by_weekday": {}}, NO_TIME),
        ({"exam_date": _on(2)}, "Pick an exam date after today."),
    ):
        refused = await client.post(f"{PLANS}/{plan['id']}/regenerate", json=body)
        assert refused.status_code == 422 and _message(refused) == message
    assert (await _active(client, course_id))["minutes_by_weekday"]["sat"] == 45  # unchanged


async def test_a_plan_for_an_exam_event_follows_the_event(client, clock):
    course_id, _ = await _course(client)
    exam_at = datetime(2027, 1, 17, 22, 30, tzinfo=UTC)  # Monday Jan 18, 00:30 in Cairo
    event = await client.post(
        "/api/v1/events",
        json={"title": "Midterm", "type": "exam", "starts_at": exam_at.isoformat(),
              "course_id": course_id},
    )  # fmt: skip
    assert event.status_code == 201, event.text
    event_id = event.json()["id"]
    created = await _create(client, course_id, exam_event_id=event_id)
    assert created.status_code == 201, created.text
    plan = created.json()
    assert plan["exam_date"] == "2027-01-18" and plan["exam_event_id"] == event_id

    later = (exam_at + timedelta(days=3)).isoformat()
    moved = await client.patch(f"/api/v1/events/{event_id}", json={"starts_at": later})
    assert moved.status_code == 200, moved.text
    again = (await client.post(f"{PLANS}/{plan['id']}/regenerate", json={})).json()
    assert again["exam_date"] == "2027-01-21" and again["days"][-1]["date"] == "2027-01-20"

    physics = await create_course(client, "Physics")
    lab = await client.post(
        "/api/v1/events",
        json={"title": "Lab exam", "type": "exam", "starts_at": exam_at.isoformat(),
              "course_id": physics},
    )  # fmt: skip
    refused = await _create(client, course_id, exam_event_id=lab.json()["id"])
    assert refused.status_code == 422 and _message(refused) == "That event is for another course."
    past = await client.post(
        "/api/v1/events",
        json={"title": "Quiz 1", "type": "quiz", "starts_at": START.isoformat(),
              "course_id": course_id},
    )  # fmt: skip
    refused = await _create(client, course_id, exam_event_id=past.json()["id"])
    assert refused.status_code == 422 and "already past" in _message(refused)
    unknown = await _create(client, course_id, exam_event_id=str(uuid.uuid4()))
    assert unknown.status_code == 404


async def test_one_plan_per_course_and_todays_study_on_the_home_page(client, clock):
    course_id, _ = await _course(client)
    old = (await _create(client, course_id, exam_date=_on(6))).json()
    new = (await _create(client, course_id, exam_date=_on(9))).json()
    assert (await _active(client, course_id))["id"] == new["id"]
    old_item = _items(old)[0]["id"]
    assert (await client.patch(f"{PLANS}/items/{old_item}", json={"done": True})).status_code == 404
    replaced = await client.post(f"{PLANS}/{old['id']}/regenerate", json={})
    assert (
        replaced.status_code == 409
        and _message(replaced) == "This plan was replaced by a newer one."
    )

    home = (await client.get(f"{PLANS}/today")).json()
    assert [(p["plan_id"], p["course_name"], p["days_left"]) for p in home] == [
        (new["id"], "Data Structures", 9)
    ]
    assert [i["id"] for i in home[0]["items"]] == [i["id"] for i in new["days"][0]["items"]]
    assert home[0]["behind_items"] == 0

    clock.advance(timedelta(days=10))  # the exam is past: off the home page
    assert (await client.get(f"{PLANS}/today")).json() == []

    assert (await client.delete(f"{PLANS}/{new['id']}")).status_code == 204
    assert await _active(client, course_id) is None
    assert (await client.delete(f"{PLANS}/{new['id']}")).status_code == 404


async def test_what_a_plan_needs(client, clock):
    course_id, _ = await _course(client)
    for body, message in (
        ({"exam_date": _on(0)}, "Pick an exam date after today."),
        ({"exam_date": _on(181)}, "Pick an exam date within the next 180 days."),
        ({"exam_date": _on(5), "minutes_by_weekday": {}}, NO_TIME),
        ({}, "Pick the exam from your events, or give its date."),
        ({"exam_date": _on(5), "exam_event_id": str(uuid.uuid4())},
         "Pick the exam from your events, or give its date."),
    ):  # fmt: skip
        refused = await _create(client, course_id, **body)
        assert refused.status_code == 422, body
        assert _message(refused) == message
    for week in ({"mon": 721}, {"funday": 30}, {"mon": -5}):
        refused = await _create(client, course_id, exam_date=_on(5), minutes_by_weekday=week)
        assert refused.status_code == 422

    empty = await create_course(client, "Empty")
    refused = await _create(client, empty, exam_date=_on(5))
    assert refused.status_code == 422 and "Upload the course's files first" in _message(refused)
    unknown = await _create(client, str(uuid.uuid4()), exam_date=_on(5))
    assert unknown.status_code in (403, 404)
    assert (await client.get(f"{PLANS}/today")).json() == []


class _Student(_As):
    async def patch(self, url, **kw):
        return await self.client.patch(url, headers=self.headers, **kw)


async def test_a_plan_is_private(people):  # noqa: F811
    _freeze(people)
    me, other = _Student(people, "friend@uni.edu"), _Student(people, "other@uni.edu")
    course_id, _ = await _course(me)
    plan = (await _create(me, course_id, exam_date=_on(7))).json()
    item = _items(plan)[0]["id"]

    looked = await other.get(f"{PLANS}/active", params={"course_id": course_id})
    assert looked.status_code in (403, 404)
    assert (await other.patch(f"{PLANS}/items/{item}", json={"done": True})).status_code == 404
    assert (await other.post(f"{PLANS}/{plan['id']}/regenerate", json={})).status_code == 404
    assert (await other.delete(f"{PLANS}/{plan['id']}")).status_code == 404
    assert (await other.get(f"{PLANS}/today")).json() == []
    assert (await _create(other, course_id, exam_date=_on(7))).status_code in (403, 404)

    mine = (await me.get(f"{PLANS}/today")).json()
    assert [p["plan_id"] for p in mine] == [plan["id"]]
    assert not any(i["done"] for i in _items(await _active(me, course_id)))
