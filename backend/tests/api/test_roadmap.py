"""The course roadmap: topics written when a file is processed, and each
student's progress, mastery and "done" marks on them."""

import uuid

from sqlalchemy import update

from app.db.models import CourseMember, Question, QuizItem
from tests.api.helpers import create_course, upload
from tests.api.test_quizzes import _answer, _Busy, _quiz
from tests.factories.files import make_pdf, words

TITLES = [
    "Arrays", "Linked Lists", "Stacks", "Queues", "Hash Tables", "Probing",
    "Trees", "Binary Search Trees", "Heaps", "Heap Sort", "Graphs", "Shortest Paths",
]  # fmt: skip
SLIDES = [(t, f"{t} are a core structure. " + words(40, t.split()[0].lower())) for t in TITLES]


def _state(client):
    return client._transport.app.state


async def _course_with_file(client, slides=SLIDES, name="Lecture5.pdf"):
    course_id = await create_course(client, "Data Structures")
    response = await upload(client, course_id, name, make_pdf(slides))
    return course_id, response.json()["material_id"]


async def _roadmap(client, course_id):
    response = await client.get(f"/api/v1/courses/{course_id}/roadmap")
    assert response.status_code == 200, response.text
    return response.json()


async def test_a_processed_file_gets_ordered_topics_covering_its_slides(client):
    course_id, material_id = await _course_with_file(client)
    roadmap = await _roadmap(client, course_id)
    topics = roadmap["topics"]
    assert not roadmap["building"]
    assert len(topics) >= 2
    assert [t["position"] for t in topics] == list(range(1, len(topics) + 1))
    assert topics[0]["name"] == "Arrays" and topics[0]["file_name"] == "Lecture5.pdf"
    assert topics[0]["page_from"] == 1 and topics[-1]["page_to"] == len(SLIDES)
    for before, after in zip(topics, topics[1:], strict=False):
        assert after["page_from"] == before["page_to"] + 1  # no gaps, no overlaps
    assert topics[1]["prereqs"] == [topics[0]["id"]]
    assert all(t["my"] == {"done": False, "progress": 0, "mastery": None, "answered": 0}
               for t in topics)  # fmt: skip
    assert roadmap["progress"] == 0 and roadmap["mastery"] is None


async def test_answers_move_the_topic_they_belong_to(client):
    course_id, material_id = await _course_with_file(client)
    first = (await _roadmap(client, course_id))["topics"][0]
    quiz = await _quiz(
        client, material_id=material_id, page_from=first["page_from"], page_to=first["page_to"]
    )
    item = quiz["items"][0]
    async with _state(client).session_factory() as session:
        quiz_item = await session.get(QuizItem, uuid.UUID(item["id"]))
        question = await session.get(Question, quiz_item.question_id)
    await _answer(client, quiz["id"], item["id"], selected_index=question.correct_index)

    topics = (await _roadmap(client, course_id))["topics"]
    assert topics[0]["my"]["answered"] == 1
    assert topics[0]["my"]["mastery"] == 1.0
    assert 0 < topics[0]["my"]["progress"] < 1
    assert all(t["my"]["answered"] == 0 for t in topics[1:])


async def test_a_topic_can_be_marked_done_and_undone(client):
    course_id, _ = await _course_with_file(client)
    topic = (await _roadmap(client, course_id))["topics"][0]
    url = f"/api/v1/topics/{topic['id']}/complete"
    assert (await client.post(url, json={"completed": True})).status_code == 204
    roadmap = await _roadmap(client, course_id)
    assert roadmap["topics"][0]["my"]["done"] is True
    assert roadmap["topics"][0]["my"]["progress"] == 1.0
    assert 0 < roadmap["progress"] < 1
    assert (await client.post(url, json={"completed": True})).status_code == 204  # twice is fine
    assert (await client.post(url, json={"completed": False})).status_code == 204
    assert (await _roadmap(client, course_id))["topics"][0]["my"]["done"] is False


async def test_unknown_course_or_topic_is_404(client):
    assert (await client.get(f"/api/v1/courses/{uuid.uuid4()}/roadmap")).status_code == 404
    url = f"/api/v1/topics/{uuid.uuid4()}/complete"
    response = await client.post(url, json={"completed": True})
    assert response.status_code == 404


async def test_a_small_file_is_one_topic_without_asking_the_ai(client, monkeypatch):
    state = _state(client)
    state.llm = _Busy(state.llm, fails=99, needle="OUTLINE")
    course_id, _ = await _course_with_file(client, SLIDES[:3], "Short.pdf")
    topics = (await _roadmap(client, course_id))["topics"]
    assert [(t["name"], t["page_from"], t["page_to"]) for t in topics] == [("Arrays", 1, 3)]


async def test_when_the_ai_is_busy_the_roadmap_is_built_on_a_later_visit(client, monkeypatch):
    monkeypatch.setattr("app.services.quiz_service.RETRY_DELAYS", (0, 0))
    monkeypatch.setattr("app.jobs.roadmap_builder.RETRY_AFTER_SECONDS", 0)
    state = _state(client)
    real = state.llm
    state.llm = _Busy(real, fails=99, needle="OUTLINE")
    course_id, _ = await _course_with_file(client)
    roadmap = await _roadmap(client, course_id)
    assert roadmap["building"] is True and roadmap["topics"] == []

    state.llm = real  # the AI is back: this visit starts the build
    await _roadmap(client, course_id)
    roadmap = await _roadmap(client, course_id)
    assert roadmap["building"] is False and len(roadmap["topics"]) >= 2


async def test_a_deleted_file_takes_its_topics_with_it(client):
    course_id, material_id = await _course_with_file(client)
    assert (await client.delete(f"/api/v1/materials/{material_id}")).status_code == 204
    assert (await _roadmap(client, course_id))["topics"] == []


# Admin edits ---------------------------------------------------------------


async def _topics(client, course_id):
    return (await _roadmap(client, course_id))["topics"]


def _shape(topics):
    return [(t["name"], t["page_from"], t["page_to"]) for t in topics]


async def test_the_admin_can_edit_and_students_cannot(client):
    course_id, _ = await _course_with_file(client)
    roadmap = await _roadmap(client, course_id)
    assert roadmap["can_edit"] is True
    topic = roadmap["topics"][0]
    async with _state(client).session_factory() as session:
        await session.execute(
            update(CourseMember)
            .where(CourseMember.course_id == uuid.UUID(course_id))
            .values(role="student")
        )
        await session.commit()
    assert (await _roadmap(client, course_id))["can_edit"] is False
    url = f"/api/v1/topics/{topic['id']}"
    assert (await client.patch(url, json={"name": "Mine"})).status_code == 403
    assert (await client.delete(url)).status_code == 403
    generate = f"/api/v1/courses/{course_id}/roadmap/generate"
    assert (await client.post(generate, json={})).status_code == 403


async def test_a_topic_can_be_renamed(client):
    course_id, _ = await _course_with_file(client)
    topic = (await _topics(client, course_id))[0]
    url = f"/api/v1/topics/{topic['id']}"
    body = {"name": "  Arrays and Lists ", "summary": "Basics."}
    assert (await client.patch(url, json=body)).status_code == 204
    renamed = (await _topics(client, course_id))[0]
    assert (renamed["name"], renamed["summary"]) == ("Arrays and Lists", "Basics.")
    assert (await client.patch(url, json={"name": " "})).status_code == 422


async def test_topics_can_be_reordered(client):
    course_id, _ = await _course_with_file(client)
    ids = [t["id"] for t in await _topics(client, course_id)]
    url = f"/api/v1/courses/{course_id}/roadmap/order"
    new = ids[::-1]
    assert (await client.put(url, json={"topic_ids": new})).status_code == 204
    after = await _topics(client, course_id)
    assert [t["id"] for t in after] == new
    assert [t["position"] for t in after] == list(range(1, len(new) + 1))
    assert (await client.put(url, json={"topic_ids": new[:-1]})).status_code == 422


async def test_neighbours_can_be_merged_and_a_topic_split(client):
    course_id, _ = await _course_with_file(client)
    a, b, *_ = await _topics(client, course_id)
    merge = f"/api/v1/topics/{b['id']}/merge"
    assert (await client.post(merge, json={"with_topic_id": a["id"]})).status_code == 204
    merged = (await _topics(client, course_id))[0]
    assert (merged["id"], merged["page_from"], merged["page_to"]) == (a["id"], 1, b["page_to"])
    assert merged["est_minutes"] == a["est_minutes"] + b["est_minutes"]

    split = f"/api/v1/topics/{a['id']}/split"
    body = {"at_page": b["page_from"], "name": "Stacks again"}
    assert (await client.post(split, json=body)).status_code == 204
    first, second, *_ = await _topics(client, course_id)
    assert _shape([first, second]) == [
        (a["name"], 1, b["page_from"] - 1),
        ("Stacks again", b["page_from"], b["page_to"]),
    ]
    assert second["prereqs"] == [first["id"]]
    for at in (1, b["page_to"] + 1):  # its first slide, or outside it
        bad = {"at_page": at, "name": "x"}
        assert (
            await client.post(f"/api/v1/topics/{second['id']}/split", json=bad)
        ).status_code == 422


async def test_only_neighbours_from_one_file_merge(client):
    course_id, _ = await _course_with_file(client)
    topics = await _topics(client, course_id)
    assert len(topics) >= 3
    url = f"/api/v1/topics/{topics[0]['id']}/merge"
    far = {"with_topic_id": topics[2]["id"]}
    assert (await client.post(url, json=far)).status_code == 422


async def test_deleting_a_topic_keeps_the_order_and_the_last_one_stays(client):
    course_id, _ = await _course_with_file(client)
    topics = await _topics(client, course_id)
    for topic in topics[1:]:
        assert (await client.delete(f"/api/v1/topics/{topic['id']}")).status_code == 204
    left = await _topics(client, course_id)
    assert [t["id"] for t in left] == [topics[0]["id"]] and left[0]["prereqs"] == []
    assert (await client.delete(f"/api/v1/topics/{topics[0]['id']}")).status_code == 409


async def test_rebuilding_replaces_a_files_topics_in_place(client):
    course_id, first_file = await _course_with_file(client)
    second = await upload(client, course_id, "Lecture6.pdf", make_pdf(SLIDES[:6]))
    second_file = second.json()["material_id"]
    topics = await _topics(client, course_id)
    first_ids = [t["id"] for t in topics if t["material_id"] == first_file]
    await client.patch(f"/api/v1/topics/{first_ids[0]}", json={"name": "Edited"})
    # The second file's topics first, then the first file's.
    order = [t["id"] for t in topics if t["material_id"] == second_file] + first_ids
    await client.put(f"/api/v1/courses/{course_id}/roadmap/order", json={"topic_ids": order})

    url = f"/api/v1/courses/{course_id}/roadmap/generate"
    response = await client.post(url, json={"material_ids": [first_file]})
    assert response.status_code == 202 and response.json() == {"files": 1}
    after = await _topics(client, course_id)
    assert [t["material_id"] for t in after][: len(order) - len(first_ids)] == [second_file] * (
        len(order) - len(first_ids)
    )
    rebuilt = [t for t in after if t["material_id"] == first_file]
    assert rebuilt[0]["name"] == "Arrays" and not set(first_ids) & {t["id"] for t in rebuilt}
    bad = {"material_ids": [str(uuid.uuid4())]}
    assert (await client.post(url, json=bad)).status_code == 422
