"""Mock exams: questions shared out over the topics, no answers while the
exam runs, answers saved as the student goes, one grading at the end, results
per topic, and the server's clock deciding when time is up."""

import uuid
from collections import Counter
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import delete, func, select, update

from app.api.deps import get_clock
from app.core.clock import FrozenClock
from app.db.models import Attempt, Exam, ExamItem, Profile, ReviewItem, Topic
from tests.api.helpers import create_course, upload
from tests.api.test_roadmap import SLIDES, _roadmap
from tests.factories.files import make_pdf

START = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
EXAMS = "/api/v1/exams"


@pytest.fixture
def clock(client) -> FrozenClock:
    frozen = FrozenClock(START)
    client._transport.app.dependency_overrides[get_clock] = lambda: frozen
    return frozen


def _state(client):
    return client._transport.app.state


def _at(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


async def _course(client) -> tuple[str, str]:
    course_id = await create_course(client, "Data Structures")
    response = await upload(client, course_id, "Lecture5.pdf", make_pdf(SLIDES))
    assert response.status_code == 202, response.text  # processed in the background
    return course_id, response.json()["material_id"]


async def _exam(client, course_id: str, **body) -> dict:
    payload = {"course_id": course_id, "duration_minutes": 30, "counts": {"mcq": 6}, **body}
    response = await client.post(EXAMS, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


async def _save(client, exam: dict, item: dict, **body):
    return await client.put(f"{EXAMS}/{exam['id']}/items/{item['id']}", json=body)


async def _key(client, item: dict) -> dict:
    """The right answer, from the exam's own copy of the question."""
    async with _state(client).session_factory() as session:
        row = await session.get(ExamItem, uuid.UUID(item["id"]))
        return row.question_snapshot


async def _count(client, query) -> int:
    async with _state(client).session_factory() as session:
        return await session.scalar(query)


async def test_questions_are_shared_over_the_topics_and_hide_the_answers(client, clock):
    course_id, _ = await _course(client)
    topics = (await _roadmap(client, course_id))["topics"]
    exam = await _exam(client, course_id, counts={"mcq": 6, "true_false": 3, "multi": 3})

    items = exam["items"]
    assert exam["status"] == "in_progress" and exam["answered"] == 0
    assert _at(exam["started_at"]) == START and _at(exam["server_time"]) == START
    assert _at(exam["ends_at"]) == START + timedelta(minutes=30)
    assert [i["position"] for i in items] == list(range(1, 13))
    assert Counter(i["type"] for i in items) == {"mcq": 6, "true_false": 3, "multi": 3}
    assert all(i["result"] is None for i in items)
    assert all("correct_index" not in i and "correct_indexes" not in i for i in items)
    assert exam["per_topic"] == [] and exam["score"] is None and exam["max_score"] == 12

    # Every topic is asked about, in roadmap order, and no question twice.
    names = [t["name"] for t in topics]
    asked = list(dict.fromkeys(i["topic"] for i in items))
    assert asked == [n for n in names if n in asked]
    assert len(asked) == min(len(names), 12)
    async with _state(client).session_factory() as session:
        ids = (await session.scalars(select(ExamItem.question_id))).all()
    assert len(set(ids)) == 12


async def test_answers_save_and_come_back_after_a_refresh(client, clock):
    course_id, _ = await _course(client)
    exam = await _exam(client, course_id, counts={"mcq": 4, "multi": 1})
    mcq = next(i for i in exam["items"] if i["type"] == "mcq")
    multi = next(i for i in exam["items"] if i["type"] == "multi")

    assert (await _save(client, exam, mcq, selected_index=2, flagged=True)).status_code == 204
    assert (await _save(client, exam, multi, selected_indexes=[3, 1, 3])).status_code == 204
    again = (await client.get(f"{EXAMS}/{exam['id']}")).json()
    saved = {i["id"]: i for i in again["items"]}
    assert (saved[mcq["id"]]["selected_index"], saved[mcq["id"]]["flagged"]) == (2, True)
    assert saved[multi["id"]]["selected_indexes"] == [1, 3]
    assert again["answered"] == 2 and again["status"] == "in_progress"

    # Changing your mind: no answer again (the flag stays as sent).
    assert (await _save(client, exam, mcq, flagged=True)).status_code == 204
    again = (await client.get(f"{EXAMS}/{exam['id']}")).json()
    assert again["answered"] == 1

    wrong_shape = await _save(client, exam, mcq, selected_indexes=[0])
    assert wrong_shape.status_code == 422
    one_on_multi = await _save(client, exam, multi, selected_index=0)
    assert one_on_multi.status_code == 422
    past_the_options = await _save(client, exam, mcq, selected_index=3 + 1)
    assert past_the_options.status_code == 422
    missing = await client.put(f"{EXAMS}/{exam['id']}/items/{uuid.uuid4()}", json={})
    assert missing.status_code == 404


async def test_submitting_grades_everything_once(client, clock):
    course_id, _ = await _course(client)
    exam = await _exam(client, course_id, counts={"mcq": 3, "multi": 2})
    mcqs = [i for i in exam["items"] if i["type"] == "mcq"]
    multis = [i for i in exam["items"] if i["type"] == "multi"]

    right = (await _key(client, mcqs[0]))["correct_index"]
    await _save(client, exam, mcqs[0], selected_index=right)
    other = (await _key(client, mcqs[1]))["correct_index"]
    await _save(client, exam, mcqs[1], selected_index=next(n for n in range(4) if n != other))
    ticks = (await _key(client, multis[0]))["correct_indexes"]
    await _save(client, exam, multis[0], selected_indexes=ticks)
    # mcqs[2] and multis[1] are left blank.

    clock.advance(timedelta(minutes=12))
    result = await client.post(f"{EXAMS}/{exam['id']}/submit")
    assert result.status_code == 200, result.text
    graded = result.json()
    assert graded["status"] == "graded" and graded["ended_by"] == "student"
    assert _at(graded["submitted_at"]) == START + timedelta(minutes=12)
    assert (graded["score"], graded["max_score"], graded["pct"]) == (2.0, 5, 0.4)
    assert graded["answered"] == 3

    by_id = {i["id"]: i["result"] for i in graded["items"]}
    assert by_id[mcqs[0]["id"]]["verdict"] == "correct"
    assert by_id[mcqs[1]["id"]]["verdict"] == "wrong"
    assert by_id[mcqs[1]["id"]]["your_answer"] is not None
    blank = by_id[mcqs[2]["id"]]
    assert blank["answered"] is False and blank["your_answer"] is None
    assert blank["explanation"] == (await _key(client, mcqs[2]))["explanation"]
    assert blank["correct_answer"]
    assert by_id[multis[0]["id"]]["verdict"] == "correct"
    assert by_id[multis[0]["id"]]["correct_indexes"] is not None
    assert all(r["citation"]["file_name"] == "Lecture5.pdf" for r in by_id.values())

    per_topic = graded["per_topic"]
    assert sum(t["max_score"] for t in per_topic) == 5
    assert sum(t["score"] for t in per_topic) == 2.0

    # The answered questions count like quiz answers; the missed one goes to review.
    exam_attempts = select(func.count()).select_from(Attempt).where(Attempt.context == "exam")
    assert await _count(client, exam_attempts) == 3
    assert await _count(client, select(func.count()).select_from(ReviewItem)) == 1

    # Submitting again changes nothing; answering after it is refused.
    again = (await client.post(f"{EXAMS}/{exam['id']}/submit")).json()
    assert again["score"] == 2.0 and await _count(client, exam_attempts) == 3
    late = await _save(client, exam, mcqs[2], selected_index=0)
    assert late.status_code == 409
    assert late.json()["error"]["message"] == "This exam is already submitted."


async def test_the_server_clock_ends_the_exam(client, clock):
    course_id, _ = await _course(client)
    exam = await _exam(client, course_id, duration_minutes=10, counts={"mcq": 5})
    first, second = exam["items"][0], exam["items"][1]

    clock.advance(timedelta(minutes=10, seconds=20))  # past the end, inside the grace
    assert (await _save(client, exam, first, selected_index=0)).status_code == 204

    clock.advance(timedelta(minutes=1))
    late = await _save(client, exam, second, selected_index=0)
    assert late.status_code == 409
    assert late.json()["error"]["message"] == "Time is up for this exam."

    # Opening it again shows the results: the time submitted it.
    ended = (await client.get(f"{EXAMS}/{exam['id']}")).json()
    assert ended["status"] == "graded" and ended["ended_by"] == "time"
    assert _at(ended["submitted_at"]) == _at(exam["ends_at"])
    assert ended["answered"] == 1


async def test_handed_in_by_the_page_at_zero_counts_as_time(client, clock):
    course_id, _ = await _course(client)
    exam = await _exam(client, course_id, duration_minutes=10, counts={"mcq": 5})
    clock.advance(timedelta(minutes=10, seconds=2))  # the page's clock hit 0
    ended = (await client.post(f"{EXAMS}/{exam['id']}/submit")).json()
    assert ended["ended_by"] == "time"
    assert _at(ended["submitted_at"]) == _at(exam["ends_at"])


async def test_one_running_exam_per_course(client, clock):
    course_id, _ = await _course(client)
    exam = await _exam(client, course_id)
    second = await client.post(
        EXAMS, json={"course_id": course_id, "duration_minutes": 30, "counts": {"mcq": 5}}
    )
    assert second.status_code == 409
    assert second.json()["error"]["message"].startswith("You have an exam running")
    await client.post(f"{EXAMS}/{exam['id']}/submit")
    await _exam(client, course_id)  # fine once the first one is submitted


async def test_picking_topics_and_whole_files(client, clock):
    course_id, material_id = await _course(client)
    topics = (await _roadmap(client, course_id))["topics"]
    picked = topics[:2]

    exam = await _exam(client, course_id, topic_ids=[t["id"] for t in picked])
    assert {i["topic"] for i in exam["items"]} <= {t["name"] for t in picked}
    await client.post(f"{EXAMS}/{exam['id']}/submit")

    nothing = await client.post(
        EXAMS,
        json={
            "course_id": course_id,
            "duration_minutes": 30,
            "counts": {"mcq": 5},
            "topic_ids": [str(uuid.uuid4())],
        },
    )
    assert nothing.status_code == 422
    assert nothing.json()["error"]["message"] == "Pick at least one topic."

    # A file without topics yet is one part, named after the file.
    async with _state(client).session_factory() as session:
        await session.execute(delete(Topic).where(Topic.material_id == uuid.UUID(material_id)))
        await session.commit()
    exam = await _exam(client, course_id, material_ids=[material_id], counts={"mcq": 5})
    assert {i["topic"] for i in exam["items"]} == {"Lecture5.pdf"}
    graded = (await client.post(f"{EXAMS}/{exam['id']}/submit")).json()
    assert [(t["topic_id"], t["name"], t["max_score"]) for t in graded["per_topic"]] == [
        (None, "Lecture5.pdf", 5)
    ]


async def test_history_newest_first(client, clock):
    course_id, _ = await _course(client)
    first = await _exam(client, course_id, counts={"mcq": 5})
    await _save(client, first, first["items"][0], selected_index=0)
    await client.post(f"{EXAMS}/{first['id']}/submit")
    clock.advance(timedelta(hours=1))
    second = await _exam(client, course_id, duration_minutes=45, counts={"mcq": 5})

    history = (await client.get(EXAMS, params={"course_id": course_id})).json()
    assert [h["id"] for h in history] == [second["id"], first["id"]]
    assert history[0]["status"] == "in_progress" and history[0]["duration_minutes"] == 45
    assert (history[1]["question_count"], history[1]["answered"]) == (5, 1)
    assert history[1]["pct"] is not None

    # An exam left open past its time is graded when the list is read.
    clock.advance(timedelta(hours=1))
    history = (await client.get(EXAMS, params={"course_id": course_id})).json()
    assert history[0]["status"] == "graded" and history[0]["ended_by"] == "time"


async def test_exams_are_private(client, clock):
    course_id, _ = await _course(client)
    exam = await _exam(client, course_id)
    someone = uuid.uuid4()
    async with _state(client).session_factory() as session:
        session.add(Profile(id=someone, display_name="someone"))
        await session.flush()
        await session.execute(update(Exam).values(user_id=someone))
        await session.commit()
    assert (await client.get(f"{EXAMS}/{exam['id']}")).status_code == 404
    assert (await _save(client, exam, exam["items"][0], selected_index=0)).status_code == 404
    assert (await client.post(f"{EXAMS}/{exam['id']}/submit")).status_code == 404
    assert (await client.get(EXAMS)).json() == []


async def test_bad_requests(client, clock):
    course_id, _ = await _course(client)

    async def post(**body):
        payload = {"course_id": course_id, "duration_minutes": 30, "counts": {"mcq": 5}, **body}
        return await client.post(EXAMS, json=payload)

    assert (await post(counts={"mcq": 4})).status_code == 422  # fewer than 5
    assert (await post(counts={"mcq": 61})).status_code == 422
    assert (await post(counts={"short": 5})).status_code == 422  # choice types only
    assert (await post(duration_minutes=5)).status_code == 422
    assert (await post(duration_minutes=181)).status_code == 422
    assert (await post(course_id=str(uuid.uuid4()))).status_code == 404

    empty = await create_course(client, "Empty")
    no_files = await client.post(
        EXAMS, json={"course_id": empty, "duration_minutes": 30, "counts": {"mcq": 5}}
    )
    assert no_files.status_code == 422
    assert no_files.json()["error"]["message"].startswith("Upload a file in Materials first")
    assert (await client.get(f"{EXAMS}/{uuid.uuid4()}")).status_code == 404
