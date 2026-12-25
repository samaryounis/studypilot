"""Stats (F16): study time from heartbeats, the streak rule, the numbers per
day and in total, mastery and weak topics. Each student sees only hers."""

import uuid
from datetime import UTC, date, datetime, timedelta

import pytest

from app.api.deps import get_clock
from app.core.clock import FrozenClock
from tests.api.helpers import create_course
from tests.api.test_past_papers import _As, people  # noqa: F401  (people: the fixture)
from tests.api.test_progress import _answer_all, _course
from tests.api.test_quizzes import _quiz
from tests.api.test_roadmap import _course_with_file, _roadmap

STATS = "/api/v1/stats"
START = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)  # Tuesday, 12:00 in Cairo
DAY1 = date(2026, 12, 1)


def _freeze(client) -> FrozenClock:
    frozen = FrozenClock(START)
    client._transport.app.dependency_overrides[get_clock] = lambda: frozen
    return frozen


@pytest.fixture
def clock(client) -> FrozenClock:
    return _freeze(client)


def _day(n: int) -> str:
    return str(DAY1 + timedelta(days=n - 1))


async def _beat(client, course_id=None, seconds=30):
    body = {"active_seconds": seconds} | ({"course_id": course_id} if course_id else {})
    return await client.post(f"{STATS}/heartbeat", json=body)


async def _study(client, clock, course_id, minutes: int) -> None:
    """Heartbeats every 30 seconds for that long."""
    for _ in range(minutes * 2):
        assert (await _beat(client, course_id)).status_code == 204
        clock.advance(timedelta(seconds=30))


async def _get(client, path, start=None, end=None, **params):
    dates = {"from": start, "to": end}
    params |= {k: v for k, v in dates.items() if v is not None}
    response = await client.get(f"{STATS}/{path}", params=params)
    assert response.status_code == 200, response.text
    return response.json()


async def _quiz_done(client, material_id, count=1, right=frozenset({1}), finish=True) -> None:
    quiz = await _quiz(client, material_id=material_id, count=count)
    await _answer_all(client, quiz, right=set(right))
    if finish:
        assert (await client.post(f"/api/v1/quizzes/{quiz['id']}/finish")).status_code == 200


async def test_heartbeats_count_time_once(client, clock):
    course_id, _ = await _course(client)
    assert (await _beat(client, course_id)).status_code == 204  # 30 s
    clock.advance(timedelta(seconds=30))
    await _beat(client, course_id)  # 30 s
    clock.advance(timedelta(seconds=5))
    await _beat(client, course_id)  # a second tab, 5 s later: 6 s, not 30
    today = (await _get(client, "activity", start=_day(1), end=_day(1)))[0]
    assert today["minutes"] == 1  # 66 seconds

    clock.advance(timedelta(seconds=60))
    await _beat(client, course_id, seconds=60)
    overview = await _get(client, "overview", start=_day(1), end=_day(1))
    assert overview["minutes"] == 2 and overview["timed_from"] == _day(1)  # 126 seconds

    for seconds in (0, 61):
        assert (await _beat(client, course_id, seconds=seconds)).status_code == 422
    assert (await _beat(client, str(uuid.uuid4()))).status_code == 404
    assert (await _beat(client)).status_code == 204  # outside any course


async def test_a_study_day_needs_real_study_once_time_is_timed(client, clock):
    course_id, material_id = await _course(client)
    streak = await _get(client, "streak")
    assert (streak["current"], streak["longest"], streak["today_done"]) == (0, 0, False)
    assert streak["today"] == {"minutes": 0, "quizzes": 0, "reviews": 0}

    # Day 1, before the site timed anything: one answer counts, as it used to.
    await _quiz_done(client, material_id, finish=False)
    assert (await _get(client, "streak"))["today_done"]

    # Day 2: timing starts. One answer is no longer enough...
    clock.advance(timedelta(days=1))
    await _beat(client, course_id)
    await _quiz_done(client, material_id, finish=False)
    streak = await _get(client, "streak")
    assert (streak["current"], streak["today_done"]) == (1, False)  # today is still open
    # ...ten active minutes are.
    await _study(client, clock, course_id, minutes=10)
    streak = await _get(client, "streak")
    assert (streak["current"], streak["today_done"]) == (2, True)
    assert streak["today"]["minutes"] == 10

    # Day 3: a finished quiz.
    clock.advance(timedelta(days=1))
    await _quiz_done(client, material_id)
    streak = await _get(client, "streak")
    assert (streak["current"], streak["longest"], streak["today"]["quizzes"]) == (3, 3, 1)

    # Day 4 until midnight in Cairo: nothing yet, the streak is alive.
    clock.advance(datetime(2026, 12, 4, 21, 59, tzinfo=UTC) - clock.now())  # 23:59 in Cairo
    streak = await _get(client, "streak")
    assert (streak["current"], streak["today_done"]) == (3, False)
    assert [d["active"] for d in streak["week"]] == [False] * 3 + [True] * 3 + [False]
    clock.advance(timedelta(minutes=2))  # Day 5, 00:01: day 4 was missed
    streak = await _get(client, "streak")
    assert (streak["current"], streak["longest"]) == (0, 3)
    assert (await client.get("/api/v1/me/streak")).json() == streak  # the header's


async def test_each_day_shows_what_was_done(client, clock):
    course_id, material_id = await _course(client)
    other_id = await create_course(client, "Physics")
    await _quiz_done(client, material_id, count=3, right={1, 2})  # day 1: 2 of 3 right
    clock.advance(timedelta(days=1))
    await _study(client, clock, course_id, minutes=5)  # day 2: 5 minutes, not enough
    clock.advance(timedelta(days=2))
    await _quiz_done(client, material_id, count=2, right={1}, finish=False)  # day 4: 1 of 2

    days = await _get(client, "activity", start=_day(1), end=_day(4))
    assert [d["date"] for d in days] == [_day(n) for n in (1, 2, 3, 4)]
    assert [d["minutes"] for d in days] == [None, 5, 0, 0]  # timed from day 2
    assert [d["questions"] for d in days] == [3, 0, 0, 2]
    assert [d["accuracy"] for d in days] == [pytest.approx(2 / 3), None, None, 0.5]
    assert [d["quizzes"] for d in days] == [1, 0, 0, 0]
    assert [d["qualifying"] for d in days] == [True, False, False, False]

    # Another course: its own numbers, but a study day is the whole day's.
    other = await _get(client, "activity", start=_day(1), end=_day(4), course_id=other_id)
    assert [d["questions"] for d in other] == [0, 0, 0, 0]
    assert [d["minutes"] for d in other] == [None, 0, 0, 0]
    assert [d["qualifying"] for d in other] == [True, False, False, False]

    total = await _get(client, "overview", start=_day(1), end=_day(4))
    assert (total["minutes"], total["questions"], total["quizzes"], total["exams"]) == (5, 5, 1, 0)
    assert total["accuracy"] == pytest.approx(3 / 5)
    assert sum(t["answered"] for t in total["by_type"]) == 5
    # Mastery per course, the same number as the course card.
    card = (await client.get(f"/api/v1/courses/{course_id}/progress")).json()
    rows = {r["name"]: r for r in total["mastery"]}
    assert rows["CS 311"]["mastery"] == pytest.approx(card["mastery"])
    assert rows["CS 311"]["topic_id"] is None and rows["Physics"]["mastery"] is None

    # The default range: the last 30 days, ending today.
    default = await _get(client, "activity")
    assert len(default) == 30 and default[-1]["date"] == _day(4)


async def test_ranges_are_checked(client, clock):
    await _course(client)
    later = await client.get(f"{STATS}/activity", params={"from": _day(5), "to": _day(1)})
    assert later.status_code == 422
    long = await client.get(f"{STATS}/activity", params={"from": "2025-01-01", "to": _day(1)})
    assert long.status_code == 422
    future = await _get(client, "activity", start=_day(1), end=_day(9))
    assert [d["date"] for d in future] == [_day(1)]  # ends today
    for path in ("activity", "overview", "weak-topics"):
        unknown = await client.get(f"{STATS}/{path}", params={"course_id": str(uuid.uuid4())})
        assert unknown.status_code == 404


async def test_mastery_by_topic_and_weak_topics(client, clock):
    course_id, material_id = await _course_with_file(client)
    assert await _get(client, "weak-topics", course_id=course_id) == []
    await _quiz_done(client, material_id, count=6, right=set())  # all wrong

    topics = (await _roadmap(client, course_id))["topics"]
    overview = await _get(client, "overview", course_id=course_id)
    assert [r["topic_id"] for r in overview["mastery"]] == [t["id"] for t in topics]
    assert [r["mastery"] for r in overview["mastery"]] == [t["my"]["mastery"] for t in topics]

    answered = {t["id"]: t["my"]["answered"] for t in topics}
    weak = await _get(client, "weak-topics", course_id=course_id)
    # All wrong: 2 recent mistakes are enough, or 3 answers under 60%.
    assert {w["topic_id"] for w in weak} == {t for t, n in answered.items() if n >= 2}
    assert all(w["recent_errors"] == answered[w["topic_id"]] for w in weak)
    assert all(w["course_name"] == "Data Structures" for w in weak)
    first = next(t for t in topics if t["id"] == weak[0]["topic_id"])
    assert (weak[0]["material_id"], weak[0]["page_from"]) == (material_id, first["page_from"])
    assert await _get(client, "weak-topics") == weak  # all courses: the same here

    clock.advance(timedelta(days=15))  # the mistakes are no longer recent
    later = await _get(client, "weak-topics", course_id=course_id)
    assert {w["topic_id"] for w in later} == {t for t, n in answered.items() if n >= 3}
    assert all(w["recent_errors"] == 0 for w in later)


class _Student(_As):
    @property
    def _transport(self):  # what the quiz helpers read the right answers through
        return self.client._transport


async def test_stats_are_private(people):  # noqa: F811
    clock = _freeze(people)
    me, other = _Student(people, "friend@uni.edu"), _Student(people, "other@uni.edu")
    course_id, material_id = await _course_with_file(me)
    await _quiz_done(me, material_id, count=2, right=set())
    await _study(me, clock, course_id, minutes=10)

    refused = await other.post(
        f"{STATS}/heartbeat", json={"course_id": course_id, "active_seconds": 30}
    )
    assert refused.status_code == 404
    for path in ("activity", "overview", "weak-topics"):
        looked = await other.get(f"{STATS}/{path}", params={"course_id": course_id})
        assert looked.status_code == 404
    theirs = (await other.get(f"{STATS}/overview")).json()
    assert (theirs["minutes"], theirs["questions"], theirs["mastery"]) == (0, 0, [])
    assert (await other.get(f"{STATS}/streak")).json()["current"] == 0
    assert (await other.get(f"{STATS}/weak-topics")).json() == []

    mine = (await me.get(f"{STATS}/overview")).json()
    assert (mine["minutes"], mine["questions"]) == (10, 2)
