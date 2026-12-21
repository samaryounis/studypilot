"""Timed quizzes: an optional limit, extra time on request, and no answers
once the time is up. Untimed quizzes are unchanged."""

from datetime import UTC, datetime, timedelta

import pytest

from app.api.deps import get_clock
from app.core.clock import FrozenClock
from tests.api.test_quizzes import _answer, _material, _quiz

START = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)


@pytest.fixture
def clock(client) -> FrozenClock:
    frozen = FrozenClock(START)
    client._transport.app.dependency_overrides[get_clock] = lambda: frozen
    return frozen


def _at(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


async def test_an_untimed_quiz_has_no_deadline(client, clock):
    quiz = await _quiz(client, material_id=await _material(client))
    assert quiz["time_limit_sec"] is None and quiz["deadline_at"] is None
    clock.advance(timedelta(days=2))
    item = quiz["items"][0]
    assert (await _answer(client, quiz["id"], item["id"], selected_index=0)).status_code == 200
    extra = await client.post(f"/api/v1/quizzes/{quiz['id']}/time", json={"minutes": 5})
    assert extra.status_code == 422


async def test_a_time_limit_sets_a_deadline(client, clock):
    quiz = await _quiz(client, material_id=await _material(client), time_limit_minutes=30)
    assert quiz["time_limit_sec"] == 1800
    assert _at(quiz["deadline_at"]) == START + timedelta(minutes=30)
    assert _at(quiz["server_time"]) == START


async def test_no_answers_after_the_time_is_up(client, clock):
    quiz = await _quiz(client, material_id=await _material(client), time_limit_minutes=1)
    first, second = quiz["items"][0], quiz["items"][1]

    clock.advance(timedelta(seconds=75))  # past the deadline, inside the grace
    assert (await _answer(client, quiz["id"], first["id"], selected_index=0)).status_code == 200

    clock.advance(timedelta(minutes=1))
    late = await _answer(client, quiz["id"], second["id"], selected_index=0)
    assert late.status_code == 409
    assert late.json()["error"]["message"] == "Time is up for this quiz."

    # Finishing still works: unanswered questions count as 0.
    finished = (await client.post(f"/api/v1/quizzes/{quiz['id']}/finish")).json()
    assert finished["answered"] == 1
    assert finished["total"] == len(quiz["items"])
    assert [p["verdict"] for p in finished["per_item"]][1:] == [None] * (len(quiz["items"]) - 1)


async def test_extra_time_moves_the_deadline(client, clock):
    quiz = await _quiz(client, material_id=await _material(client), time_limit_minutes=10)
    url = f"/api/v1/quizzes/{quiz['id']}/time"

    clock.advance(timedelta(minutes=9))
    added = await client.post(url, json={"minutes": 15})
    assert added.status_code == 200, added.text
    assert _at(added.json()["deadline_at"]) == START + timedelta(minutes=25)

    clock.advance(timedelta(minutes=10))  # past the first deadline, before the new one
    item = quiz["items"][0]
    assert (await _answer(client, quiz["id"], item["id"], selected_index=0)).status_code == 200
    reloaded = (await client.get(f"/api/v1/quizzes/{quiz['id']}")).json()
    assert _at(reloaded["deadline_at"]) == START + timedelta(minutes=25)
    assert reloaded["time_limit_sec"] == 600  # the original choice is kept


async def test_extra_time_cannot_revive_a_quiz_that_ran_out(client, clock):
    quiz = await _quiz(client, material_id=await _material(client), time_limit_minutes=1)
    url = f"/api/v1/quizzes/{quiz['id']}/time"
    clock.advance(timedelta(minutes=5))
    assert (await client.post(url, json={"minutes": 10})).status_code == 409

    await client.post(f"/api/v1/quizzes/{quiz['id']}/finish")
    assert (await client.post(url, json={"minutes": 10})).status_code == 409


async def test_time_limit_rules(client, clock):
    material_id = await _material(client)
    for bad in (0, -5, 24 * 60 + 1):
        response = await client.post(
            "/api/v1/quizzes", json={"material_id": material_id, "time_limit_minutes": bad}
        )
        assert response.status_code == 422, bad
    quiz = await _quiz(client, material_id=material_id, time_limit_minutes=1)
    for bad in (0, 24 * 60 + 1):
        response = await client.post(f"/api/v1/quizzes/{quiz['id']}/time", json={"minutes": bad})
        assert response.status_code == 422, bad
