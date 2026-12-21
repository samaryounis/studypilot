"""Progress: mastery from quiz answers, the slides to review, "Quiz me on
these", and the study streak."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.api.deps import get_clock
from app.core.clock import FrozenClock
from app.db.models import Question
from tests.api.helpers import create_course, upload
from tests.api.test_quizzes import SLIDES, _answer, _quiz, make_pdf

START = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)  # 12:00 in Cairo


@pytest.fixture
def clock(client) -> FrozenClock:
    frozen = FrozenClock(START)
    client._transport.app.dependency_overrides[get_clock] = lambda: frozen
    return frozen


async def _course(client) -> tuple[str, str]:
    course_id = await create_course(client, "CS 311")
    response = await upload(client, course_id, "Lecture4.pdf", make_pdf(SLIDES))
    return course_id, response.json()["material_id"]


async def _right_option(client, question: str) -> int:
    async with client._transport.app.state.session_factory() as session:
        return await session.scalar(
            select(Question.correct_index).where(Question.question == question)
        )


async def _answer_all(client, quiz: dict, right: set[int]) -> None:
    """Answers every item: right for the positions given, wrong otherwise."""
    for item in quiz["items"]:
        correct = await _right_option(client, item["question"])
        pick = correct if item["position"] in right else (correct + 1) % 4
        response = await _answer(client, quiz["id"], item["id"], selected_index=pick)
        assert response.status_code == 200, response.text


async def _progress(client, course_id: str) -> dict:
    response = await client.get(f"/api/v1/courses/{course_id}/progress")
    assert response.status_code == 200, response.text
    return response.json()


async def test_no_answers_no_mastery(client, clock):
    course_id, _ = await _course(client)
    progress = await _progress(client, course_id)
    assert progress["mastery"] is None and progress["week_change"] is None
    assert progress["answered"] == 0 and progress["weak_spots"] == []


async def test_mastery_and_review_list_follow_the_answers(client, clock):
    course_id, material_id = await _course(client)
    quiz = await _quiz(client, material_id=material_id, count=4)
    await _answer_all(client, quiz, right={1, 2, 3})

    progress = await _progress(client, course_id)
    assert progress["answered"] == 4
    assert progress["mastery"] == 0.75
    assert progress["week_change"] is None  # nothing before this week
    assert progress["to_review"] == 1
    [spot] = progress["weak_spots"]
    assert spot["wrong"] == 1 and spot["material_id"] == material_id and spot["page"] >= 1
    assert spot["label"]


async def test_quiz_me_on_these_asks_the_missed_ones_again(client, clock):
    course_id, material_id = await _course(client)
    quiz = await _quiz(client, material_id=material_id, count=4)
    await _answer_all(client, quiz, right={1, 3})
    missed = {i["question"] for i in quiz["items"] if i["position"] in {2, 4}}

    response = await client.post("/api/v1/quizzes/review", json={"course_id": course_id})
    assert response.status_code == 201, response.text
    review = response.json()
    assert {i["question"] for i in review["items"]} == missed
    assert review["material_ids"] == [material_id]

    # A week later, both are answered right: the list empties and mastery rises.
    clock.advance(timedelta(days=8))
    for item in review["items"]:
        right = await _right_option(client, item["question"])
        assert (await _answer(client, review["id"], item["id"], selected_index=right)).is_success

    progress = await _progress(client, course_id)
    assert progress["mastery"] == 1.0
    assert progress["week_change"] == 0.5
    assert progress["weak_spots"] == [] and progress["to_review"] == 0
    again = await client.post("/api/v1/quizzes/review", json={"course_id": course_id})
    assert again.status_code == 422
    assert again.json()["error"]["message"].startswith("Nothing to review yet")


async def test_progress_of_someone_elses_course_is_not_found(client, clock):
    response = await client.get(f"/api/v1/courses/{'0' * 8}-0000-0000-0000-{'0' * 12}/progress")
    assert response.status_code == 404


async def test_streak_counts_study_days(client, clock):
    empty = (await client.get("/api/v1/me/streak")).json()
    assert empty["current"] == 0 and not empty["today_done"]
    assert len(empty["week"]) == 7 and not any(d["active"] for d in empty["week"])

    _, material_id = await _course(client)
    for day in range(3):  # three days in a row, one answer each
        quiz = await _quiz(client, material_id=material_id, count=1)
        await _answer_all(client, quiz, right={1})
        if day < 2:
            clock.advance(timedelta(days=1))

    streak = (await client.get("/api/v1/me/streak")).json()
    assert streak["current"] == 3 and streak["today_done"]
    assert [d["active"] for d in streak["week"]] == [False] * 4 + [True] * 3

    clock.advance(timedelta(days=1))  # a new day, nothing done yet: still alive
    streak = (await client.get("/api/v1/me/streak")).json()
    assert streak["current"] == 3 and not streak["today_done"]

    clock.advance(timedelta(days=1))  # a whole day missed
    assert (await client.get("/api/v1/me/streak")).json()["current"] == 0
