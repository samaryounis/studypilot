"""Questions written ahead of time: after an upload, and after each quiz."""

from sqlalchemy import select

from app.db.models import Chunk, Question
from app.jobs.question_prep import TARGET
from app.repositories.question_repo import QuestionRepository
from app.services.quiz_service import slide_windows
from tests.api.test_quizzes import _Busy, _material, _quiz


def _state(client):
    return client._transport.app.state


async def _ready_per_window(client, user_id=None) -> list[dict[str, int]]:
    async with _state(client).session_factory() as session:
        chunks = list((await session.scalars(select(Chunk).order_by(Chunk.chunk_index))).all())
        repo = QuestionRepository(session)
        return [await repo.count_by_type([c.id for c in w], user_id) for w in slide_windows(chunks)]


async def _my_id(client):
    return (await client.get("/api/v1/me")).json()["id"]


async def test_an_uploaded_file_gets_every_type_ready(client, monkeypatch):
    monkeypatch.setattr(_state(client).settings, "prepare_questions", True)
    await _material(client)
    for ready in await _ready_per_window(client):
        assert all(ready.get(t, 0) >= k for t, k in TARGET.items()), ready


async def test_a_quiz_on_prepared_slides_needs_no_ai(client, monkeypatch):
    monkeypatch.setattr(_state(client).settings, "prepare_questions", True)
    monkeypatch.setattr("app.services.quiz_service.RETRY_DELAYS", (0, 0))
    material_id = await _material(client)
    state = _state(client)
    state.llm = _Busy(state.llm, fails=99, needle="")  # every AI call fails now
    quiz = await _quiz(client, material_id=material_id, counts={"true_false": 3, "multi": 2})
    assert sorted(i["type"] for i in quiz["items"]) == ["multi"] * 2 + ["true_false"] * 3


async def test_after_a_quiz_its_questions_are_replaced_for_next_time(client, monkeypatch):
    monkeypatch.setattr(_state(client).settings, "prepare_questions", True)
    material_id = await _material(client)
    await _quiz(client, material_id=material_id, counts={"true_false": 3})
    user_id = await _my_id(client)
    for ready in await _ready_per_window(client, user_id):
        assert ready.get("true_false", 0) >= TARGET["true_false"], ready


async def test_a_failing_ai_does_not_break_the_upload(client, monkeypatch):
    monkeypatch.setattr(_state(client).settings, "prepare_questions", True)
    monkeypatch.setattr("app.services.quiz_service.RETRY_DELAYS", (0, 0))
    state = _state(client)
    state.llm = _Busy(state.llm, fails=99, needle="Create exactly these questions")
    material_id = await _material(client)
    status = (await client.get(f"/api/v1/materials/{material_id}/status")).json()
    assert status["status"] == "ready"
    async with state.session_factory() as session:
        assert (await session.scalars(select(Question))).first() is None
