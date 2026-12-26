"""Past papers: an old exam is read (its choice questions, time and style),
a question like each one is written from the course's slides, and exams like
the paper ask them in its order, new ones each time. Ideas the files don't
cover are left out, and looked for again on request. Private to the student.

The offline fake AI reads the PDF's printed text (it can't see pages) and
writes one question per old one, so these tests check the plumbing and the
rules, not the AI's judgement."""

import uuid

import pymupdf
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select

from app.core.config import get_settings
from app.core.security import JWTVerifier
from app.db.models import Exam, ExamItem, PastPaper, Question
from app.jobs import past_papers as jobs
from app.main import create_app
from app.repositories.allowed_user_repo import AllowedUserRepository
from tests.api.helpers import create_course, upload
from tests.api.test_auth import bearer
from tests.api.test_roadmap import SLIDES
from tests.factories.files import make_pdf
from tests.fakes.tokens import SUPABASE_URL, StaticJWKClient, make_token

EXAMS = "/api/v1/exams"
PAPERS = "/api/v1/past-papers"

FINAL = make_pdf(
    [
        (
            "Data Structures Final Exam",
            "Time allowed: 2 hours\n"
            "1. Which structure keeps its elements next to each other in memory?\n"
            "a) Arrays b) Linked lists c) Trees d) Graphs e) Heaps\n"
            "Part II: True or False\n"
            "2. Stacks are a core structure. (T/F)\n"
            "3. Which are core structures here? Choose all that apply.\n"
            "a) Arrays b) Stacks c) Queues d) Sockets\n"
            "4. Explain how a hash table handles collisions.",
        )
    ]
)
# Its second question is about something no slide mentions.
WITH_A_GAP = make_pdf(
    [
        (
            "Midterm",
            "1. Which structure keeps its elements next to each other in memory?\n"
            "a) Arrays b) Linked lists c) Trees d) Graphs\n"
            "2. Which cipher suite does TLS negotiate during the handshake?\n"
            "a) RSA b) Caesar c) Vigenere d) Enigma",
        )
    ]
)
WRITTEN_ONLY = make_pdf([("Final", "1. Explain heaps.\n2. Prove that heap sort is n log n.")])


def _state(client):
    return client._transport.app.state


async def _course(client) -> str:
    course_id = await create_course(client, "Data Structures")
    response = await upload(client, course_id, "Lecture5.pdf", make_pdf(SLIDES))
    assert response.status_code == 202, response.text
    return course_id


async def _upload(client, course_id: str, *files: tuple[str, bytes, str]):
    return await client.post(
        f"/api/v1/courses/{course_id}/past-papers",
        files=[("files", f) for f in files],
    )


async def _paper(client, course_id: str, content: bytes = FINAL, name="final2025.pdf") -> dict:
    """Uploaded, read and prepared (the background work runs before the
    test client returns)."""
    response = await _upload(client, course_id, (name, content, "application/pdf"))
    assert response.status_code == 202, response.text
    assert response.json()["status"] == "reading"
    return await _get(client, response.json()["id"])


async def _get(client, paper_id: str) -> dict:
    response = await client.get(f"{PAPERS}/{paper_id}")
    assert response.status_code == 200, response.text
    return response.json()


async def _start(client, paper_id: str, minutes: int = 30) -> dict:
    response = await client.post(f"{PAPERS}/{paper_id}/exams", json={"duration_minutes": minutes})
    assert response.status_code == 201, response.text
    return response.json()


async def _questions(client, paper_id: str) -> list[Question]:
    async with _state(client).session_factory() as session:
        rows = await session.scalars(
            select(Question)
            .where(Question.past_paper_id == uuid.UUID(paper_id))
            .order_by(Question.paper_slot, Question.created_at)
        )
        return list(rows)


async def test_an_old_exam_is_read_and_a_question_like_each_one_is_written(client):
    course_id = await _course(client)
    paper = await _paper(client, course_id)

    assert paper["status"] == "ready" and paper["error"] is None and not paper["busy"]
    assert paper["title"] == "Data Structures Final Exam"
    assert paper["duration_minutes"] == 120 and paper["pages"] == 1
    assert paper["style"] and paper["other_questions"] == 1  # the hash table essay
    assert paper["question_count"] == paper["ready_count"] == 3
    assert paper["type_counts"] == {"mcq": 1, "true_false": 1, "multi": 1}
    assert [(s["number"], s["type"], s["ready"], s["missing"]) for s in paper["slots"]] == [
        ("1", "mcq", True, False),
        ("2", "true_false", True, False),
        ("3", "multi", True, False),
    ]
    # Written questions on the paper: their share of its time is unknown.
    assert paper["suggested_minutes"] == 10

    written = await _questions(client, paper["id"])
    assert [(q.paper_slot, q.type) for q in written] == [
        (0, "mcq"),
        (1, "true_false"),
        (2, "multi"),
    ]
    assert len(written[0].options) == 5  # the doctor's number of options
    assert all(q.chunk_id is not None and q.status == "active" for q in written)


async def test_questions_like_a_paper_stay_out_of_normal_quizzes(client):
    course_id = await _course(client)
    paper = await _paper(client, course_id)
    material = (await client.get(f"/api/v1/courses/{course_id}/materials")).json()[0]
    quiz = await client.post(
        "/api/v1/quizzes", json={"material_ids": [material["id"]], "count": 10}
    )
    assert quiz.status_code == 201, quiz.text
    styled = {str(q.id) for q in await _questions(client, paper["id"])}
    async with _state(client).session_factory() as session:
        asked = {
            str(q)
            for q in await session.scalars(
                select(Question.id).where(Question.past_paper_id.is_not(None))
            )
        }
    assert asked == styled  # the quiz's questions were not taken for the paper
    texts = {q.question for q in await _questions(client, paper["id"])}
    assert not texts & {i["question"] for i in quiz.json()["items"]}


async def test_an_exam_like_the_paper_follows_its_order_and_asks_new_ones_next_time(client):
    course_id = await _course(client)
    paper = await _paper(client, course_id)

    first = await _start(client, paper["id"], minutes=45)
    assert first["paper_title"] == "Data Structures Final Exam"
    assert first["past_paper_id"] == paper["id"] and first["duration_minutes"] == 45
    assert [i["type"] for i in first["items"]] == ["mcq", "true_false", "multi"]
    assert len(first["items"][0]["options"]) == 5
    assert all(i["result"] is None for i in first["items"])

    # After the start, each question it used got a new one for next time.
    written = await _questions(client, paper["id"])
    assert sorted(q.paper_slot for q in written) == [0, 0, 1, 1, 2, 2]

    graded = (await client.post(f"{EXAMS}/{first['id']}/submit")).json()
    assert graded["status"] == "graded" and graded["max_score"] == 3
    # Results per roadmap topic, from the slide each question came from.
    assert sum(t["max_score"] for t in graded["per_topic"]) == 3
    assert all(t["topic_id"] for t in graded["per_topic"])

    second = await _start(client, paper["id"])
    async with _state(client).session_factory() as session:
        ids = {
            exam_id: set(
                await session.scalars(
                    select(ExamItem.question_id).where(ExamItem.exam_id == uuid.UUID(exam_id))
                )
            )
            for exam_id in (first["id"], second["id"])
        }
    assert len(ids[second["id"]]) == 3 and not ids[first["id"]] & ids[second["id"]]

    history = (await client.get(EXAMS, params={"course_id": course_id})).json()
    assert [h["paper_title"] for h in history] == ["Data Structures Final Exam"] * 2
    listed = (await client.get(f"/api/v1/courses/{course_id}/past-papers")).json()
    assert [p["exams_taken"] for p in listed] == [2]


async def test_one_exam_at_a_time_and_only_once_the_questions_are_written(client):
    course_id = await _course(client)
    paper = await _paper(client, course_id)
    exam = await _start(client, paper["id"])
    again = await client.post(f"{PAPERS}/{paper['id']}/exams", json={"duration_minutes": 30})
    assert again.status_code == 409 and "Finish it first" in again.json()["error"]["message"]
    await client.post(f"{EXAMS}/{exam['id']}/submit")

    async with _state(client).session_factory() as session:
        row = await session.get(PastPaper, uuid.UUID(paper["id"]))
        row.status = "writing"  # e.g. looking for missing ideas again
        await session.commit()
    early = await client.post(f"{PAPERS}/{paper['id']}/exams", json={"duration_minutes": 30})
    assert early.status_code == 409 and "still being written" in early.json()["error"]["message"]
    busy = await client.post(f"{PAPERS}/{paper['id']}/retry")
    assert busy.status_code == 409


async def test_ideas_not_in_the_files_are_left_out_then_looked_for_again(client):
    course_id = await _course(client)
    paper = await _paper(client, course_id, WITH_A_GAP, "midterm.pdf")
    assert paper["status"] == "ready"
    assert [(s["ready"], s["missing"]) for s in paper["slots"]] == [(True, False), (False, True)]
    assert paper["ready_count"] == 1
    exam = await _start(client, paper["id"])
    assert len(exam["items"]) == 1
    await client.post(f"{EXAMS}/{exam['id']}/submit")

    # The student uploads the lecture it was about, and asks to look again.
    tls = make_pdf([("TLS", "The TLS handshake negotiates a cipher suite such as RSA.")])
    assert (await upload(client, course_id, "Security.pdf", tls)).status_code == 202
    retried = await client.post(f"{PAPERS}/{paper['id']}/retry")
    assert retried.status_code == 202 and retried.json()["status"] == "writing"
    paper = await _get(client, paper["id"])
    assert paper["status"] == "ready"
    assert [(s["ready"], s["missing"]) for s in paper["slots"]] == [(True, False), (True, False)]


async def test_an_exam_with_only_written_questions_or_no_questions_fails_with_a_reason(client):
    course_id = await _course(client)
    written = await _paper(client, course_id, WRITTEN_ONLY, "essays.pdf")
    assert written["status"] == "failed" and "only written questions" in written["error"]

    # A photo: the offline AI can't see pages, so it finds no questions.
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 300, 400), False)
    pix.clear_with(255)
    photo = await _upload(client, course_id, ("page1.png", pix.tobytes("png"), "image/png"))
    assert photo.status_code == 202, photo.text
    failed = await _get(client, photo.json()["id"])
    assert failed["status"] == "failed" and "No choice questions" in failed["error"]
    start = await client.post(f"{PAPERS}/{failed['id']}/exams", json={"duration_minutes": 30})
    assert start.status_code == 409


async def test_a_failed_reading_is_tried_again(client, monkeypatch):
    course_id = await _course(client)
    calls = []

    async def busy(self, files, **_):
        calls.append(len(files))
        raise jobs.AIUnavailable("busy")

    monkeypatch.setattr(jobs.PastPaperReader, "read", busy)
    monkeypatch.setattr(jobs.quiz_service, "RETRY_DELAYS", ())
    paper = await _paper(client, course_id)
    assert paper["status"] == "failed" and "couldn't read" in paper["error"]

    monkeypatch.undo()
    retried = await client.post(f"{PAPERS}/{paper['id']}/retry")
    assert retried.status_code == 202 and retried.json()["status"] == "reading"
    assert (await _get(client, paper["id"]))["status"] == "ready"
    assert calls == [1]


async def test_bad_files_are_refused(client):
    course_id = await _course(client)
    text = await _upload(client, course_id, ("notes.txt", b"just some text", "text/plain"))
    assert text.status_code == 422 and "PDF" in text.json()["error"]["message"]
    none = await client.post(f"/api/v1/courses/{course_id}/past-papers")
    assert none.status_code == 422


async def test_deleting_a_paper_keeps_its_exams_and_the_answers(client):
    course_id = await _course(client)
    paper = await _paper(client, course_id)
    exam = await _start(client, paper["id"])
    await client.put(
        f"{EXAMS}/{exam['id']}/items/{exam['items'][0]['id']}", json={"selected_index": 0}
    )
    await client.post(f"{EXAMS}/{exam['id']}/submit")
    storage = _state(client).storage
    paths = [f["path"] for f in (await _stored(client, paper["id"])).files]
    assert await storage.download(paths[0])

    assert (await client.delete(f"{PAPERS}/{paper['id']}")).status_code == 204
    assert (await client.get(f"{PAPERS}/{paper['id']}")).status_code == 404
    with pytest.raises(FileNotFoundError):
        await storage.download(paths[0])
    async with _state(client).session_factory() as session:
        statuses = set(
            await session.scalars(select(Question.status).where(Question.paper_slot.is_not(None)))
        )
        exams = await session.scalar(select(func.count()).select_from(Exam))
    assert statuses == {"retired"} and exams == 1
    history = (await client.get(EXAMS, params={"course_id": course_id})).json()
    assert history[0]["paper_title"] == "Data Structures Final Exam"
    assert history[0]["past_paper_id"] is None


async def _stored(client, paper_id: str) -> PastPaper:
    async with _state(client).session_factory() as session:
        return await session.get(PastPaper, uuid.UUID(paper_id))


# ---- two people ------------------------------------------------------------


@pytest.fixture
async def people(settings, _migrated):
    """Signed-in app where a student may upload one old exam a day."""
    secured = settings.model_copy(
        update={
            "auth_mode": "supabase",
            "supabase_url": SUPABASE_URL,
            "admin_emails": "me@uni.edu",
            "daily_paper_limit": 1,
        }
    )
    app = create_app(secured)
    app.dependency_overrides[get_settings] = lambda: secured
    async with app.router.lifespan_context(app):
        app.state.jwt_verifier = JWTVerifier(SUPABASE_URL, jwk_client=StaticJWKClient())
        async with app.state.session_factory() as session:
            await AllowedUserRepository(session).add("friend@uni.edu", added_by=None)
            await AllowedUserRepository(session).add("other@uni.edu", added_by=None)
            await session.commit()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            yield c


class _As:
    def __init__(self, client: AsyncClient, email: str):
        self.client = client
        self.headers = bearer(make_token(email=email, sub=str(uuid.uuid4())))

    async def get(self, url, **kw):
        return await self.client.get(url, headers=self.headers, **kw)

    async def post(self, url, **kw):
        return await self.client.post(url, headers=self.headers, **kw)

    async def delete(self, url, **kw):
        return await self.client.delete(url, headers=self.headers, **kw)


async def test_a_paper_is_private_and_uploads_have_a_daily_limit(people):
    friend, other = _As(people, "friend@uni.edu"), _As(people, "other@uni.edu")
    course_id = await create_course(friend, "Data Structures")
    paper = await _upload(friend, course_id, ("final.pdf", FINAL, "application/pdf"))
    assert paper.status_code == 202, paper.text
    paper_id = paper.json()["id"]

    assert (await other.get(f"{PAPERS}/{paper_id}")).status_code == 404
    assert (await other.delete(f"{PAPERS}/{paper_id}")).status_code == 404
    started = await other.post(f"{PAPERS}/{paper_id}/exams", json={"duration_minutes": 30})
    assert started.status_code == 404
    assert (await other.get(f"/api/v1/courses/{course_id}/past-papers")).status_code in (403, 404)

    second = await _upload(friend, course_id, ("final2.pdf", FINAL, "application/pdf"))
    assert second.status_code == 429 and "daily limit" in second.json()["error"]["message"]
