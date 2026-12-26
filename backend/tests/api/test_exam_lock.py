"""While a mock exam runs, its course's tutor, search and quizzes wait;
planner replies and other courses don't. The minute loop submits exams whose
time ran out, and exams count toward the daily limit of quizzes."""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app.db.models import Attempt, Exam
from app.jobs.exam_expiry import close_overdue_exams
from tests.api.helpers import create_course, upload
from tests.api.test_exams import _course, _exam, _save, _state, clock  # noqa: F401
from tests.api.test_limits import _As, _course_with_slides, limited  # noqa: F401
from tests.factories.files import make_pdf, words

pytestmark = pytest.mark.usefixtures("clock")
CHAT = "/api/v1/chat/threads"


async def _ask(client, course_id: str | None, question: str = "What is a heap?"):
    body = {"question": question} | ({"course_id": course_id} if course_id else {})
    return await client.post("/api/v1/ask", json=body)


async def test_the_course_tutor_waits_until_the_exam_is_submitted(client):
    course_id, material_id = await _course(client)
    thread = (await client.post(CHAT, json={"course_id": course_id})).json()["id"]
    exam = await _exam(client, course_id)

    asked = await client.post(f"{CHAT}/{thread}/messages", json={"content": "What is a heap?"})
    assert asked.status_code == 409
    error = asked.json()["error"]
    assert error["code"] == "exam_running" and error["details"] == {"exam_id": exam["id"]}
    assert error["message"].startswith("You're taking a mock exam in this course.")
    streamed = await client.post(
        f"{CHAT}/{thread}/messages/stream", json={"content": "What is a heap?"}
    )
    assert "event: error" in streamed.text and "exam_running" in streamed.text
    # "Show me the slides about X" is a search: it waits too.
    slides = await client.post(
        f"{CHAT}/{thread}/messages", json={"content": "Show me the slides about heaps"}
    )
    assert slides.status_code == 409 and slides.json()["error"]["code"] == "exam_running"

    # What's due and reminders aren't course content: they still work.
    due = await client.post(f"{CHAT}/{thread}/messages", json={"content": "What's due?"})
    assert due.status_code == 200, due.text
    assert due.json()["assistant_message"]["status"] == "planner"

    assert (await _ask(client, course_id)).status_code == 409
    search = await client.post("/api/v1/search", json={"query": "heap", "course_id": course_id})
    assert search.status_code == 409
    quiz = await client.post("/api/v1/quizzes", json={"material_id": material_id})
    assert quiz.status_code == 409
    assert quiz.json()["error"]["code"] == "exam_running"

    await client.post(f"/api/v1/exams/{exam['id']}/submit")
    again = await client.post(f"{CHAT}/{thread}/messages", json={"content": "What is a heap?"})
    assert again.status_code == 200, again.text
    assert (await _ask(client, course_id)).status_code == 200


async def test_other_courses_are_not_locked(client):
    course_id, _ = await _course(client)
    other = await create_course(client, "Networks")
    slides = [("Routing", "Routing picks the path a packet takes. " + words(45, "route"))]
    await upload(client, other, "Net1.pdf", make_pdf(slides))
    await _exam(client, course_id)

    assert (await _ask(client, other, "What does routing pick?")).status_code == 200
    # Asking across all courses leaves out the one in the exam.
    everywhere = await _ask(client, None, "What is a heap?")
    assert everywhere.status_code == 200
    assert all(c["file_name"] == "Net1.pdf" for c in everywhere.json()["citations"])


async def test_the_minute_loop_submits_exams_whose_time_is_up(client, clock):  # noqa: F811
    course_id, _ = await _course(client)
    exam = await _exam(client, course_id, duration_minutes=10, counts={"mcq": 5})
    await _save(client, exam, exam["items"][0], selected_index=0)
    app = client._transport.app

    clock.advance(timedelta(minutes=10, seconds=10))  # inside the grace: not yet
    assert await close_overdue_exams(app, clock) == 0
    clock.advance(timedelta(minutes=1))
    assert await close_overdue_exams(app, clock) == 1
    assert await close_overdue_exams(app, clock) == 0  # only once

    async with _state(client).session_factory() as session:
        graded = await session.get(Exam, uuid.UUID(exam["id"]))
        assert (graded.status, graded.ended_by) == ("graded", "time")
        assert graded.submitted_at == graded.ends_at
        stored = select(func.count()).select_from(Attempt).where(Attempt.context == "exam")
        assert await session.scalar(stored) == 1
    assert (await _ask(client, course_id)).status_code == 200  # the tutor is back


async def test_an_exam_counts_toward_the_daily_limit(limited):  # noqa: F811
    friend = _As(limited, "friend@uni.edu")
    course_id, material_id = await _course_with_slides(friend)
    exam = await friend.post(
        "/api/v1/exams",
        json={"course_id": course_id, "duration_minutes": 30, "counts": {"mcq": 5}},
    )
    assert exam.status_code == 201, exam.text
    await friend.post(f"/api/v1/exams/{exam.json()['id']}/submit")

    quiz = await friend.post("/api/v1/quizzes", json={"material_id": material_id, "count": 1})
    assert quiz.status_code == 429
    assert "quizzes and exams today" in quiz.json()["error"]["message"]
    assert (await friend.get("/api/v1/me/usage")).json()["quizzes_used"] == 1
