"""Flashcards (made from slides, kept by choice) and the review schedule."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.api.deps import get_clock
from app.core.clock import FrozenClock
from app.db.models import Question, QuizItem
from tests.api.helpers import create_course, upload
from tests.api.test_quizzes import SLIDES
from tests.factories.files import make_pdf

START = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)  # 12:00 in Cairo


@pytest.fixture
def clock(client) -> FrozenClock:
    frozen = FrozenClock(START)
    client._transport.app.dependency_overrides[get_clock] = lambda: frozen
    return frozen


async def _material(client) -> str:
    course_id = await create_course(client, "CS 311")
    return (await upload(client, course_id, "Lecture4.pdf", make_pdf(SLIDES))).json()["material_id"]


async def _draft(client, material_id, page_from=1, page_to=3) -> list[dict]:
    response = await client.post(
        f"/api/v1/materials/{material_id}/flashcards/draft",
        json={"ranges": [{"page_from": page_from, "page_to": page_to}]},
    )
    assert response.status_code == 200, response.text
    return response.json()["cards"]


async def test_cards_are_drafts_until_kept(client, clock):
    material_id = await _material(client)
    cards = await _draft(client, material_id, 1, 3)
    assert 1 <= len(cards) <= 9  # up to 3 per slide
    assert {c["status"] for c in cards} == {"draft"}
    assert all(1 <= c["page"] <= 3 and c["file_name"] == "Lecture4.pdf" for c in cards)
    assert (await client.get("/api/v1/flashcards")).json() == []  # drafts aren't "my cards"

    keep = [cards[0]["id"]]
    kept = await client.post("/api/v1/flashcards/keep", json={"card_ids": keep})
    assert kept.json() == {"kept": 1}
    mine = (await client.get(f"/api/v1/flashcards?material_id={material_id}")).json()
    assert [c["id"] for c in mine] == keep
    assert mine[0]["status"] == "active" and mine[0]["next_review"] is not None

    # The other drafts of that request are gone.
    again = await client.post("/api/v1/flashcards/keep", json={"card_ids": [cards[-1]["id"]]})
    assert len(cards) == 1 or again.status_code == 404


async def test_kept_cards_are_reviewed_with_spaced_repetition(client, clock):
    material_id = await _material(client)
    cards = await _draft(client, material_id, 1, 2)
    await client.post("/api/v1/flashcards/keep", json={"card_ids": [c["id"] for c in cards]})

    due = (await client.get("/api/v1/review/due")).json()
    assert due["due"] == len(cards) == len(due["items"])
    item = due["items"][0]
    assert item["item_type"] == "flashcard" and item["new"] is True
    assert item["card"]["front"] and item["page"] in (1, 2)

    answer = await client.post(f"/api/v1/review/{item['id']}/answer", json={"rating": "good"})
    assert answer.json()["interval_days"] == 1
    assert (await client.get("/api/v1/review/count")).json()["due"] == len(cards) - 1

    clock.advance(timedelta(days=1))  # its next day: due again, then 6 days later
    due = (await client.get("/api/v1/review/due")).json()
    assert item["id"] in [i["id"] for i in due["items"]]
    again = await client.post(f"/api/v1/review/{item['id']}/answer", json={"rating": "good"})
    assert again.json()["interval_days"] == 6


async def _correct_index(client, quiz_item_id: str) -> int:
    async with client._transport.app.state.session_factory() as session:
        item = await session.get(QuizItem, uuid.UUID(quiz_item_id))
        return (await session.get(Question, item.question_id)).correct_index


async def test_missed_quiz_questions_come_back_tomorrow(client, clock):
    material_id = await _material(client)
    quiz = (await client.post("/api/v1/quizzes", json={"material_id": material_id})).json()
    first = quiz["items"][0]
    wrong = (await _correct_index(client, first["id"]) + 1) % 4
    feedback = await client.post(
        f"/api/v1/quizzes/{quiz['id']}/answers",
        json={"quiz_item_id": first["id"], "selected_index": wrong},
    )
    assert feedback.json()["verdict"] == "wrong"
    assert (await client.get("/api/v1/review/count")).json()["due"] == 0  # not today

    clock.advance(timedelta(days=1))
    due = (await client.get("/api/v1/review/due")).json()
    [question] = [i for i in due["items"] if i["item_type"] == "question"]
    q = question["question"]
    assert q["type"] == "mcq" and len(q["options"]) == 4 and q["correct_index"] is not None
    assert question["file_name"] == "Lecture4.pdf" and question["page"] >= 1
    checked = await client.post(
        f"/api/v1/review/{question['id']}/answer", json={"verdict": "correct"}
    )
    assert checked.json()["interval_days"] == 1
    assert (await client.get("/api/v1/review/count")).json()["due"] == 0


async def test_cards_from_the_slides_a_chat_answer_used(client, clock):
    material_id = await _material(client)
    response = await client.post(
        f"/api/v1/materials/{material_id}/flashcards/draft",
        json={"ranges": [{"page_from": 1, "page_to": 1}, {"page_from": 4, "page_to": 5}]},
    )
    pages = {c["page"] for c in response.json()["cards"]}
    assert pages and pages <= {1, 4, 5}


async def test_cards_can_be_edited_and_deleted(client, clock):
    material_id = await _material(client)
    card = (await _draft(client, material_id, 1, 1))[0]
    await client.post("/api/v1/flashcards/keep", json={"card_ids": [card["id"]]})
    edited = await client.patch(
        f"/api/v1/flashcards/{card['id']}",
        json={"front": "What is merge sort?", "back": "Split, sort, merge."},
    )
    assert edited.json()["front"] == "What is merge sort?"
    assert (await client.delete(f"/api/v1/flashcards/{card['id']}")).status_code == 204
    assert (await client.get("/api/v1/flashcards")).json() == []
    assert (await client.get("/api/v1/review/count")).json()["due"] == 0


async def test_bad_requests_are_refused(client, clock):
    material_id = await _material(client)
    url = f"/api/v1/materials/{material_id}/flashcards/draft"
    assert (
        await client.post(url, json={"ranges": [{"page_from": 3, "page_to": 1}]})
    ).status_code == 422
    assert (
        await client.post(url, json={"ranges": [{"page_from": 50, "page_to": 60}]})
    ).status_code == 422
    bad = await client.post("/api/v1/review/00000000-0000-0000-0000-000000000000/answer", json={})
    assert bad.status_code == 422  # neither rating nor verdict
