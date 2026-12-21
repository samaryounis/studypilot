"""The course roadmap: topics written when a file is processed, and each
student's progress, mastery and "done" marks on them."""

import uuid

from app.db.models import Question, QuizItem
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
