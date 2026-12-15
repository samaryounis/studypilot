import uuid

from sqlalchemy import func, select

from app.db.models import Attempt, Question
from tests.api.helpers import create_course, upload
from tests.factories.files import make_pdf, words

SLIDES = [
    ("Merge Sort", "Merge sort splits the array into two halves. " + words(45, "merge")),
    ("Quicksort", "Quicksort partitions the array around a pivot. " + words(45, "pivot")),
    ("Master Theorem", "The master theorem solves divide and conquer recurrences. " + words(45)),
    ("Best Case", "The best case happens when the pivot splits evenly. " + words(45, "best")),
    ("Worst Case", "The worst case happens when the pivot is the smallest. " + words(45, "worst")),
]


async def _material(client) -> str:
    course_id = await create_course(client, "CS 311")
    response = await upload(client, course_id, "Lecture4.pdf", make_pdf(SLIDES))
    return response.json()["material_id"]


async def _quiz(client, **body) -> dict:
    response = await client.post("/api/v1/quizzes", json=body)
    assert response.status_code == 201, response.text
    return response.json()


async def _answer(client, quiz_id, item_id, **body):
    return await client.post(
        f"/api/v1/quizzes/{quiz_id}/answers", json={"quiz_item_id": item_id, **body}
    )


async def _count(client, model) -> int:
    async with client._transport.app.state.session_factory() as session:
        return await session.scalar(select(func.count()).select_from(model))


async def test_default_quiz_is_one_mcq_and_two_short_without_answers(client):
    material_id = await _material(client)
    quiz = await _quiz(client, material_id=material_id)
    assert [i["type"] for i in quiz["items"]] == ["mcq", "short", "short"]
    mcq = quiz["items"][0]
    assert len(mcq["options"]) == 4
    assert all(i["result"] is None and i["status"] == "pending" for i in quiz["items"])
    assert "correct_index" not in mcq and "reference_answer" not in mcq  # no peeking


async def test_full_quiz_flow_grades_and_stores_scores(client):
    material_id = await _material(client)
    quiz = await _quiz(client, material_id=material_id)
    mcq, short1, short2 = quiz["items"]

    # A choice: graded by code, shows the right option and the source slide.
    fb = (await _answer(client, quiz["id"], mcq["id"], selected_index=0)).json()
    assert fb["verdict"] in ("correct", "wrong")
    assert fb["correct_answer"] in mcq["options"]
    assert fb["citation"]["file_name"] == "Lecture4.pdf"
    assert fb["next_item"]["id"] == short1["id"]

    # A blank short answer scores 0.
    blank = (await _answer(client, quiz["id"], short1["id"], answer_text="I don't know")).json()
    assert (blank["verdict"], blank["score"]) == ("wrong", 0.0)

    # A short answer graded by the (fake) LLM: copying the reference is "correct".
    async with client._transport.app.state.session_factory() as session:
        ref = await session.scalar(
            select(Question.reference_answer).where(Question.question == short2["question"])
        )
    good = (await _answer(client, quiz["id"], short2["id"], answer_text=ref)).json()
    assert (good["verdict"], good["score"]) == ("correct", 1.0)
    assert good["next_item"] is None

    finish = (await client.post(f"/api/v1/quizzes/{quiz['id']}/finish")).json()
    assert finish["answered"] == finish["total"] == 3
    expected = round((fb["score"] + 0.0 + 1.0) / 3, 4)
    assert finish["score"] == expected
    assert await _count(client, Attempt) == 3

    final = (await client.get(f"/api/v1/quizzes/{quiz['id']}")).json()
    assert final["status"] == "finished" and final["score"] == expected
    assert final["items"][2]["result"]["your_answer"] == ref


async def test_an_item_cannot_be_answered_twice(client):
    quiz = await _quiz(client, material_id=await _material(client))
    item = quiz["items"][1]["id"]
    assert (await _answer(client, quiz["id"], item, answer_text="pivot")).status_code == 200
    again = await _answer(client, quiz["id"], item, answer_text="better answer")
    assert again.status_code == 409
    assert await _count(client, Attempt) == 1


async def test_cannot_answer_after_finishing(client):
    quiz = await _quiz(client, material_id=await _material(client))
    finish = (await client.post(f"/api/v1/quizzes/{quiz['id']}/finish")).json()
    assert (finish["answered"], finish["score"]) == (0, 0.0)
    response = await _answer(client, quiz["id"], quiz["items"][0]["id"], selected_index=0)
    assert response.status_code == 409


async def test_page_range_and_types(client):
    material_id = await _material(client)
    quiz = await _quiz(
        client, material_id=material_id, page_from=4, page_to=5, count=2, types=["true_false"]
    )
    assert [i["type"] for i in quiz["items"]] == ["true_false", "true_false"]
    async with client._transport.app.state.session_factory() as session:
        questions = list(await session.scalars(select(Question)))
    # Every generated question is grounded in a slide inside the range.
    assert questions and all(q.chunk_id for q in questions)
    for item in quiz["items"]:
        fb = (await _answer(client, quiz["id"], item["id"], selected_index=0)).json()
        assert fb["citation"]["page_start"] in (4, 5)


async def test_questions_are_reused_from_the_bank(client):
    material_id = await _material(client)
    await _quiz(client, material_id=material_id)
    generated = await _count(client, Question)
    await _quiz(client, material_id=material_id)
    assert await _count(client, Question) == generated  # no new generation


async def test_wrong_answers_come_back_first(client):
    material_id = await _material(client)
    first = await _quiz(client, material_id=material_id, count=1, types=["short"])
    item = first["items"][0]
    await _answer(client, first["id"], item["id"], answer_text="no idea, maybe a heap")
    second = await _quiz(client, material_id=material_id, count=1, types=["short"])
    assert second["items"][0]["question"] == item["question"]


async def test_errors(client):
    material_id = await _material(client)
    unknown = await client.post("/api/v1/quizzes", json={"material_id": str(uuid.uuid4())})
    assert unknown.status_code == 404
    reversed_range = await client.post(
        "/api/v1/quizzes", json={"material_id": material_id, "page_from": 4, "page_to": 2}
    )
    assert reversed_range.status_code == 422
    empty_range = await client.post(
        "/api/v1/quizzes", json={"material_id": material_id, "page_from": 50}
    )
    assert empty_range.status_code == 422
    assert (await client.get(f"/api/v1/quizzes/{uuid.uuid4()}")).status_code == 404


async def test_answers_are_revealed_only_after_answering(client):
    quiz = await _quiz(client, material_id=await _material(client))
    await _answer(client, quiz["id"], quiz["items"][1]["id"], answer_text="a pivot")
    items = (await client.get(f"/api/v1/quizzes/{quiz['id']}")).json()["items"]
    assert [i["result"] is not None for i in items] == [False, True, False]
    assert items[1]["result"]["your_answer"] == "a pivot"
