"""Study Partner Mode: a guided session through the course roadmap, section
by section, with a short quiz after each one, that can be left and resumed."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import update

from app.db.models import Question, Quiz, QuizItem, StudySessionSection
from app.domain.path_planner import split_pages
from app.repositories.chunk_repo import ChunkRepository
from app.repositories.question_repo import QuestionRepository
from tests.api.helpers import create_course, upload
from tests.api.test_past_papers import _As, people  # noqa: F401 (a fixture)
from tests.api.test_quizzes import _answer, _Busy, _quiz
from tests.api.test_roadmap import SLIDES, _course_with_file, _roadmap, _state
from tests.factories.files import make_pdf
from tests.unit.test_path_planner import plain

SESSIONS = "/api/v1/study-sessions"


async def _start(client, course_id, **body):
    response = await client.post(SESSIONS, json={"course_id": course_id, **body})
    assert response.status_code == 201, response.text
    return response.json()


async def _complete(client, session, section=None):
    section = section or session["current_section"]
    return await client.post(f"{SESSIONS}/{session['id']}/sections/{section['id']}/complete")


async def _answer_all(client, quiz, right=None):
    """Answers each question right or wrong (the stored correct option or the
    reference answer, else something unrelated), then finishes the quiz."""
    right = right or [True] * len(quiz["items"])
    bodies = []
    async with _state(client).session_factory() as db:
        for item, good in zip(quiz["items"], right, strict=True):
            question = await db.get(
                Question, (await db.get(QuizItem, uuid.UUID(item["id"]))).question_id
            )
            if question.type == "short":
                bodies.append({"answer_text": question.reference_answer if good else "zzz"})
            else:
                wrong = (question.correct_index + 1) % len(question.options)
                bodies.append({"selected_index": question.correct_index if good else wrong})
    for item, body in zip(quiz["items"], bodies, strict=True):
        response = await _answer(client, quiz["id"], item["id"], **body)
        assert response.status_code == 200, response.text
    finished = await client.post(f"/api/v1/quizzes/{quiz['id']}/finish")
    assert finished.status_code == 200, finished.text
    return finished.json()


async def _know_well(client, material_id, topic):
    """Right answers on a topic, and marked done: mastered."""
    quiz = await _quiz(
        client, material_id=material_id, page_from=topic["page_from"], page_to=topic["page_to"]
    )
    await _answer_all(client, quiz)
    done = await client.post(f"/api/v1/topics/{topic['id']}/complete", json={"completed": True})
    assert done.status_code == 204, done.text


async def test_a_session_follows_the_roadmap_in_sections_and_says_why(client):
    course_id, _ = await _course_with_file(client)
    topics = (await _roadmap(client, course_id))["topics"]
    session = await _start(client, course_id)

    assert session["state"] == "reading" and session["course_name"] == "Data Structures"
    assert plain(session["why_this_order"]) == (
        f"Starting with {topics[0]['name']}, the first topic in your course's order "
        "you haven't mastered yet."
    )
    sections = session["sections"]
    assert [(s["topic_id"], s["page_from"], s["page_to"]) for s in sections] == [
        (t["id"], a, b) for t in topics for a, b in split_pages(t["page_from"], t["page_to"])
    ]
    assert [s["position"] for s in sections] == list(range(1, len(sections) + 1))
    assert [s["status"] for s in sections] == ["reading"] + ["pending"] * (len(sections) - 1)
    assert sections[0]["title"] == topics[0]["name"]
    assert sections[0]["file_name"] == "Lecture5.pdf"
    assert session["current_section"] == sections[0]
    assert session["summary"] is None

    listed = (await client.get(SESSIONS)).json()
    assert [
        (s["id"], s["current_title"], s["sections_done"], s["sections_total"]) for s in listed
    ] == [(session["id"], sections[0]["title"], 0, len(sections))]
    assert (await client.get(f"{SESSIONS}/{session['id']}")).json() == session

    # Part of "Download my data".
    data = (await client.get("/api/v1/me/export")).json()["data"]
    assert [s["id"] for s in data["study_sessions"]] == [session["id"]]
    assert [s["position"] for s in data["study_session_steps"]] == [s["position"] for s in sections]


async def test_i_finished_starts_the_section_quiz_and_next_moves_on(client):
    course_id, _ = await _course_with_file(client)
    session = await _start(client, course_id)
    first = session["current_section"]
    advance = f"{SESSIONS}/{session['id']}/advance"
    assert (await client.post(advance)).status_code == 409  # still reading

    done = await _complete(client, session)
    assert done.status_code == 200, done.text
    quiz, after = done.json()["quiz"], done.json()["session"]
    assert [i["type"] for i in quiz["items"]] == ["mcq", "short", "short"]
    assert (quiz["page_from"], quiz["page_to"]) == (first["page_from"], first["page_to"])
    assert after["state"] == "quizzing"
    assert after["current_section"]["status"] == "quizzing"
    assert after["current_section"]["quiz_id"] == quiz["id"]
    async with _state(client).session_factory() as db:
        assert (await db.get(Quiz, uuid.UUID(quiz["id"]))).source == "session"

    assert (await _complete(client, session)).status_code == 409  # one quiz per section
    assert (await client.post(advance)).status_code == 409  # the quiz isn't finished

    await _answer_all(client, quiz)
    moved = await client.post(advance)
    assert moved.status_code == 200, moved.text
    moved = moved.json()
    assert moved["sections"][0]["status"] == "completed" and moved["sections"][0]["score"] == 1.0
    assert moved["state"] == "reading" and moved["current_section"]["position"] == 2
    assert moved["current_section"]["status"] == "reading"

    roadmap = await _roadmap(client, course_id)
    assert roadmap["topics"][0]["my"]["done"] is True  # all of its sections are completed
    assert roadmap["topics"][1]["my"]["done"] is False


async def test_it_resumes_where_it_was_and_ends_with_a_summary(client):
    course_id, _ = await _course_with_file(client)
    session = await _start(client, course_id)
    first, second = session["sections"][0], session["sections"][1]
    quiz = (await _complete(client, session)).json()["quiz"]
    finished = await _answer_all(client, quiz, right=[True, True, False])
    assert finished["score"] < 0.7  # not mastered: a weak topic
    await client.post(f"{SESSIONS}/{session['id']}/advance")
    beat = await client.post(
        "/api/v1/stats/heartbeat",
        json={"course_id": course_id, "active_seconds": 60, "study_session_id": session["id"]},
    )
    assert beat.status_code == 204, beat.text

    # Closing the page and coming back later: the same place.
    resumed = (await client.get(f"{SESSIONS}/{session['id']}")).json()
    assert resumed["state"] == "reading" and resumed["current_section"]["id"] == second["id"]

    ended = await client.post(f"{SESSIONS}/{session['id']}/end")
    assert ended.status_code == 200, ended.text
    assert plain(ended.json()["next_steps"]) == [
        f"Go over {first['topic_name']} again: the questions you missed are waiting in Review.",
        f"Next time, continue with {second['title']}.",
    ]
    assert ended.json() | {"next_steps": None} == {
        "sections_done": 1,
        "sections_total": len(session["sections"]),
        "avg_score": pytest.approx(finished["score"]),
        "minutes": 1,
        "weak_topics": [first["topic_name"]],
        "next_steps": None,
    }
    assert (await client.post(f"{SESSIONS}/{session['id']}/end")).json() == ended.json()
    after = (await client.get(f"{SESSIONS}/{session['id']}")).json()
    assert after["state"] == "done" and after["current_section"] is None
    assert after["summary"] == ended.json() and after["ended_at"] is not None
    late = await _complete(client, session, second)
    assert late.status_code == 409 and "ended" in late.json()["error"]["message"]
    assert (await client.get(SESSIONS)).json() == []


async def test_finishing_the_last_section_ends_the_session(client):
    course_id, _ = await _course_with_file(client)
    last = (await _roadmap(client, course_id))["topics"][-1]
    session = await _start(client, course_id, topic_id=last["id"])
    assert [s["topic_id"] for s in session["sections"]] == [last["id"]]

    quiz = (await _complete(client, session)).json()["quiz"]
    await _answer_all(client, quiz)
    done = (await client.post(f"{SESSIONS}/{session['id']}/advance")).json()
    assert done["state"] == "done" and done["current_section"] is None
    assert done["summary"]["sections_done"] == 1 and done["summary"]["weak_topics"] == []
    assert plain(done["summary"]["next_steps"]) == [
        "You finished this path. A mock exam is a good way to check the whole course."
    ]
    again = await client.post(f"{SESSIONS}/{session['id']}/advance")  # pressed twice
    assert again.status_code == 200 and again.json()["summary"] == done["summary"]


async def test_known_topics_are_skipped_unless_chosen_and_a_new_session_replaces_the_old(client):
    course_id, material_id = await _course_with_file(client)
    topics = (await _roadmap(client, course_id))["topics"]
    first = topics[0]
    await _know_well(client, material_id, first)

    skipping = await _start(client, course_id)
    assert skipping["sections"][0]["topic_id"] == topics[1]["id"]
    assert "Skipping 1 topic you already know well (80% or more)." in plain(
        skipping["why_this_order"]
    )
    assert first["id"] not in {s["topic_id"] for s in skipping["sections"]}

    chosen = await _start(client, course_id, topic_id=first["id"])
    assert chosen["sections"][0]["topic_id"] == first["id"]
    assert plain(chosen["why_this_order"]) == f"Starting with {first['name']}, as you asked."
    old = (await client.get(f"{SESSIONS}/{skipping['id']}")).json()
    assert old["state"] == "abandoned" and old["current_section"] is None
    replaced = await _complete(client, skipping, skipping["sections"][0])
    assert replaced.status_code == 409 and "newer" in replaced.json()["error"]["message"]
    assert [s["id"] for s in (await client.get(SESSIONS)).json()] == [chosen["id"]]

    everything = await _start(client, course_id, restudy=True)
    assert {s["topic_id"] for s in everything["sections"]} == {t["id"] for t in topics}

    for topic in topics[1:]:
        await _know_well(client, material_id, topic)
    nothing = await client.post(SESSIONS, json={"course_id": course_id})
    assert nothing.status_code == 422
    assert "already know every topic" in nothing.json()["error"]["message"]


async def test_a_weak_prerequisite_comes_first(client):
    course_id, material_id = await _course_with_file(client)
    first, second = (await _roadmap(client, course_id))["topics"][:2]
    assert second["prereqs"] == [first["id"]]
    quiz = await _quiz(
        client, material_id=material_id, page_from=first["page_from"], page_to=first["page_to"]
    )
    await _answer_all(client, quiz, right=[False, False, False])

    session = await _start(client, course_id, topic_id=second["id"])
    assert [s["topic_id"] for s in session["sections"]][:2] == [first["id"], second["id"]]
    assert plain(session["why_this_order"]) == (
        f"Start with {first['name']} because {second['name']} builds on it, "
        f"and your score on {first['name']} is under 50%."
    )


async def test_a_topic_can_be_named_in_words(client):
    course_id, _ = await _course_with_file(client)
    second = (await _roadmap(client, course_id))["topics"][1]
    session = await _start(client, course_id, topic_hint=f"  {second['name'].upper()} ")
    assert session["sections"][0]["topic_id"] == second["id"]
    assert plain(session["why_this_order"]) == f"Starting with {second['name']}, as you asked."


async def test_slides_with_nothing_to_ask_about_complete_at_once(client):
    course_id, _ = await _course_with_file(client)
    session = await _start(client, course_id)
    async with _state(client).session_factory() as db:
        await db.execute(
            update(StudySessionSection)
            .where(StudySessionSection.id == uuid.UUID(session["current_section"]["id"]))
            .values(page_from=90, page_to=91)  # no slide text there
        )
        await db.commit()
    done = await _complete(client, session)
    assert done.status_code == 200, done.text
    assert done.json()["quiz"] is None
    after = done.json()["session"]
    assert after["sections"][0]["status"] == "completed" and after["sections"][0]["score"] is None
    assert after["state"] == "reading" and after["current_section"]["position"] == 2


async def test_wrong_requests(client):
    course_id, _ = await _course_with_file(client)
    session = await _start(client, course_id)
    topic_id = session["sections"][0]["topic_id"]

    both = await client.post(
        SESSIONS, json={"course_id": course_id, "topic_id": topic_id, "topic_hint": "trees"}
    )
    assert both.status_code == 422
    unknown_topic = await client.post(
        SESSIONS, json={"course_id": course_id, "topic_id": str(uuid.uuid4())}
    )
    assert unknown_topic.status_code == 404
    unknown_course = await client.post(SESSIONS, json={"course_id": str(uuid.uuid4())})
    assert unknown_course.status_code in (403, 404)
    empty = await client.post(SESSIONS, json={"course_id": await create_course(client, "Empty")})
    assert empty.status_code == 422 and "no topics yet" in empty.json()["error"]["message"]

    assert (await client.get(f"{SESSIONS}/{uuid.uuid4()}")).status_code == 404
    not_current = await _complete(client, session, session["sections"][1])
    assert not_current.status_code == 409
    assert "isn't the section you're on" in not_current.json()["error"]["message"]


async def test_a_session_is_private(people):  # noqa: F811 (the fixture)
    friend, other = _As(people, "friend@uni.edu"), _As(people, "other@uni.edu")
    course_id = await create_course(friend, "Data Structures")
    uploaded = await upload(friend, course_id, "Lecture5.pdf", make_pdf(SLIDES))
    assert uploaded.status_code in (201, 202), uploaded.text
    started = await friend.post(SESSIONS, json={"course_id": course_id})
    assert started.status_code == 201, started.text
    session = started.json()
    section_id = session["current_section"]["id"]

    assert (await other.get(f"{SESSIONS}/{session['id']}")).status_code == 404
    url = f"{SESSIONS}/{session['id']}/sections/{section_id}/complete"
    assert (await other.post(url)).status_code == 404
    assert (await other.post(f"{SESSIONS}/{session['id']}/advance")).status_code == 404
    assert (await other.post(f"{SESSIONS}/{session['id']}/end")).status_code == 404
    assert (await other.get(SESSIONS)).json() == []
    assert (await other.post(SESSIONS, json={"course_id": course_id})).status_code in (403, 404)


async def test_a_section_quiz_prefers_questions_for_her_level(client):
    course_id, material_id = await _course_with_file(client)
    async with _state(client).session_factory() as db:
        chunk = (await ChunkRepository(db).list_for_range(uuid.UUID(material_id), 1, 1))[0]
        now = datetime.now(UTC)
        for age, difficulty in ((60, "medium"), (0, "hard")):  # the medium one is older
            db.add(
                Question(
                    created_at=now - timedelta(minutes=age),
                    course_id=uuid.UUID(course_id),
                    chunk_id=chunk.id,
                    type="mcq",
                    difficulty=difficulty,
                    question=f"A {difficulty} question?",
                    options=["a", "b", "c", "d"],
                    correct_index=0,
                    reference_answer="a",
                )
            )
            await db.flush()
        repo, someone = QuestionRepository(db), uuid.uuid4()
        plain = await repo.candidates_for_chunks([chunk.id], someone, ["mcq"], limit=1)
        hard = await repo.candidates_for_chunks(
            [chunk.id], someone, ["mcq"], limit=1, prefer_difficulty="hard"
        )
        assert [q.difficulty for q in plain] == ["medium"]
        assert [q.difficulty for q in hard] == ["hard"]


async def test_the_section_quiz_is_written_while_she_reads(client, monkeypatch):
    state = _state(client)
    monkeypatch.setattr(state.settings, "prepare_questions", True)
    monkeypatch.setattr("app.services.quiz_service.RETRY_DELAYS", (0, 0))
    course_id, _ = await _course_with_file(client)
    session = await _start(client, course_id)  # prepares the first section's questions

    state.llm = _Busy(state.llm, fails=99, needle="")  # every AI call fails from now on
    done = await _complete(client, session)
    assert done.status_code == 200, done.text
    assert [i["type"] for i in done.json()["quiz"]["items"]] == ["mcq", "short", "short"]
