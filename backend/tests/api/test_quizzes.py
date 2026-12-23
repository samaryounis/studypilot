import uuid
from datetime import timedelta

from sqlalchemy import func, select

from app.db.models import Attempt, Chunk, Question, QuizItem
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


async def test_default_quiz_is_all_multiple_choice_without_answers(client):
    material_id = await _material(client)
    quiz = await _quiz(client, material_id=material_id)
    assert [i["type"] for i in quiz["items"]] == ["mcq", "mcq", "mcq"]
    mcq = quiz["items"][0]
    assert len(mcq["options"]) == 4
    assert all(i["result"] is None and i["status"] == "pending" for i in quiz["items"])
    assert "correct_index" not in mcq and "reference_answer" not in mcq  # no peeking


async def test_full_quiz_flow_grades_and_stores_scores(client):
    # Short answers are no longer the default, but the API still offers them.
    # The types repeat as a pattern: mcq, short, mcq.
    material_id = await _material(client)
    quiz = await _quiz(client, material_id=material_id, types=["mcq", "short"])
    mcq, short, mcq2 = quiz["items"]
    assert [i["type"] for i in quiz["items"]] == ["mcq", "short", "mcq"]

    # A choice: graded by code, shows the right option and the source slide.
    fb = (await _answer(client, quiz["id"], mcq["id"], selected_index=0)).json()
    assert fb["verdict"] in ("correct", "wrong")
    assert fb["correct_answer"] in mcq["options"]
    assert fb["citation"]["file_name"] == "Lecture4.pdf"
    assert fb["next_item"]["id"] == short["id"]

    # A short answer graded by the (fake) LLM: copying the reference is "correct".
    async with client._transport.app.state.session_factory() as session:
        ref = await session.scalar(
            select(Question.reference_answer).where(Question.question == short["question"])
        )
    good = (await _answer(client, quiz["id"], short["id"], answer_text=ref)).json()
    assert (good["verdict"], good["score"]) == ("correct", 1.0)
    assert good["next_item"]["id"] == mcq2["id"]

    # "I don't know" scores 0.
    blank = (await _answer(client, quiz["id"], mcq2["id"], answer_text="I don't know")).json()
    assert (blank["verdict"], blank["score"]) == ("wrong", 0.0)
    assert blank["next_item"] is None

    finish = (await client.post(f"/api/v1/quizzes/{quiz['id']}/finish")).json()
    assert finish["answered"] == finish["total"] == 3
    expected = round((fb["score"] + 1.0 + 0.0) / 3, 4)
    assert finish["score"] == expected
    assert await _count(client, Attempt) == 3

    final = (await client.get(f"/api/v1/quizzes/{quiz['id']}")).json()
    assert final["status"] == "finished" and final["score"] == expected
    assert final["items"][1]["result"]["your_answer"] == ref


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


async def test_questions_are_spread_over_the_slides(client):
    """Several questions on one slide don't crowd a quiz: each slide's first
    question comes before any slide's second."""
    material_id = await _material(client)
    await _quiz(client, material_id=material_id)  # fills the bank
    async with client._transport.app.state.session_factory() as session:
        model = await session.scalar(select(Question).where(Question.type == "mcq").limit(1))
        columns = [c.name for c in Question.__table__.columns if c.name not in ("id", "created_at")]
        for n in range(4):  # older than the rest, so they used to be picked first
            clone = Question(**{c: getattr(model, c) for c in columns})
            clone.created_at = model.created_at - timedelta(days=1, minutes=n)
            session.add(clone)
        await session.commit()

    quiz = await _quiz(client, material_id=material_id, count=3)
    async with client._transport.app.state.session_factory() as session:
        slides = [
            (
                await session.get(
                    Question, (await session.get(QuizItem, uuid.UUID(i["id"]))).question_id
                )
            ).chunk_id
            for i in quiz["items"]
        ]
    assert len(set(slides)) == 3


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


# Quizzes on several files

OTHER_SLIDES = [
    ("Hashing", "A hash table maps keys to buckets with a hash function. " + words(45, "hash")),
    ("Collisions", "Chaining stores colliding keys in a list per bucket. " + words(45, "chain")),
    ("Load factor", "The load factor is keys divided by buckets. " + words(45, "load")),
    ("Rehashing", "Rehashing grows the table when it gets too full. " + words(45, "grow")),
]


async def _two_files(client) -> tuple[str, str, str]:
    course_id = await create_course(client, "CS 311")
    first = await upload(client, course_id, "Lecture4.pdf", make_pdf(SLIDES))
    second = await upload(client, course_id, "Lecture5.pdf", make_pdf(OTHER_SLIDES))
    return course_id, first.json()["material_id"], second.json()["material_id"]


async def test_one_quiz_on_two_files_mixes_both(client):
    _, first, second = await _two_files(client)
    quiz = await _quiz(client, material_ids=[first, second], count=4)
    assert quiz["material_ids"] == [first, second]
    assert quiz["material_id"] is None
    assert len(quiz["items"]) == 4

    files = []
    for item in quiz["items"]:
        body = {"answer_text": "I don't know"}
        if item["options"]:
            body = {"selected_index": 0}
        feedback = (await _answer(client, quiz["id"], item["id"], **body)).json()
        files.append(feedback["citation"]["file_name"])
    # Shared out evenly and mixed: file 1, file 2, file 1, file 2.
    assert files == ["Lecture4.pdf", "Lecture5.pdf", "Lecture4.pdf", "Lecture5.pdf"]


async def test_one_file_still_works_both_ways(client):
    _, first, _ = await _two_files(client)
    old_form = await _quiz(client, material_id=first, count=1)
    new_form = await _quiz(client, material_ids=[first, first], count=1)  # duplicates merged
    for quiz in (old_form, new_form):
        assert (quiz["material_id"], quiz["material_ids"]) == (first, [first])


async def test_multi_file_rules(client):
    course_id, first, second = await _two_files(client)
    both = [first, second]
    cases = [
        {"material_ids": both, "page_from": 1},  # a slide range needs one file
        {"material_ids": both, "count": 1},  # more files than questions
        {"material_ids": both, "material_id": first},  # one form only
        {"material_ids": []},
    ]
    for body in cases:
        response = await client.post("/api/v1/quizzes", json=body)
        assert response.status_code == 422, body

    other_course = await create_course(client, "Other")
    elsewhere = await upload(client, other_course, "Other.pdf", make_pdf(OTHER_SLIDES[:1]))
    mixed = await client.post(
        "/api/v1/quizzes",
        json={"material_ids": [first, elsewhere.json()["material_id"]], "count": 2},
    )
    assert mixed.status_code == 422
    assert "same course" in mixed.json()["error"]["message"]


# Big quizzes


async def test_up_to_99_questions(client):
    course_id = await create_course(client, "CS 311")
    slides = [(f"Topic {n}", f"Fact {n} about sorting. " + words(45, f"kw{n}")) for n in range(12)]
    material_id = (await upload(client, course_id, "Big.pdf", make_pdf(slides))).json()[
        "material_id"
    ]
    too_many = await client.post("/api/v1/quizzes", json={"material_id": material_id, "count": 100})
    assert too_many.status_code == 422
    quiz = await _quiz(client, material_id=material_id, count=25)
    assert len(quiz["items"]) == 25  # three windows of slides, one AI call each
    assert {i["type"] for i in quiz["items"]} == {"mcq"}
    assert len({i["question"] for i in quiz["items"]}) == 25


async def test_questions_come_from_the_whole_file(client, monkeypatch):
    # Pretend each slide fills a whole AI call, so the file has 5 windows.
    monkeypatch.setattr("app.services.quiz_service.GENERATION_TOKEN_BUDGET", 1)
    material_id = await _material(client)
    # true_false: the fake can write one from a single slide (MCQ needs 4).
    quiz = await _quiz(client, material_id=material_id, count=5, types=["true_false"])
    async with client._transport.app.state.session_factory() as session:
        pages = await session.scalars(
            select(Chunk.page_start)
            .join(Question, Question.chunk_id == Chunk.id)
            .where(Question.question.in_([i["question"] for i in quiz["items"]]))
        )
        assert sorted(pages) == [1, 2, 3, 4, 5]  # not just the first slides


async def test_finished_quiz_reveals_every_answer(client):
    quiz = await _quiz(client, material_id=await _material(client))
    first = quiz["items"][0]
    await _answer(client, quiz["id"], first["id"], selected_index=1)

    running = (await client.get(f"/api/v1/quizzes/{quiz['id']}")).json()
    assert running["items"][0]["result"]["selected_index"] == 1
    assert running["items"][1]["result"] is None  # not before the end

    await client.post(f"/api/v1/quizzes/{quiz['id']}/finish")
    done = (await client.get(f"/api/v1/quizzes/{quiz['id']}")).json()
    answered, skipped = done["items"][0], done["items"][1]
    assert answered["result"]["correct_index"] in range(4)
    assert answered["result"]["answered"] and not skipped["result"]["answered"]
    assert skipped["result"]["verdict"] == "wrong" and skipped["result"]["score"] == 0
    assert skipped["result"]["selected_index"] is None
    assert skipped["result"]["correct_index"] in range(4)
    assert skipped["result"]["citation"]["file_name"] == "Lecture4.pdf"


async def test_counts_pick_how_many_of_each_type(client):
    material_id = await _material(client)
    quiz = await _quiz(
        client, material_id=material_id, counts={"mcq": 2, "true_false": 1, "multi": 1}
    )
    assert [i["type"] for i in quiz["items"]] == ["mcq", "true_false", "multi", "mcq"]
    multi = quiz["items"][2]
    assert len(multi["options"]) == 4 and "correct_indexes" not in multi  # no peeking


async def test_counts_need_at_least_one_question(client):
    material_id = await _material(client)
    response = await client.post(
        "/api/v1/quizzes", json={"material_id": material_id, "counts": {"mcq": 0}}
    )
    assert response.status_code == 422


async def _right_options(client, item_id) -> list[int]:
    async with client._transport.app.state.session_factory() as session:
        item = await session.get(QuizItem, uuid.UUID(item_id))
        question = await session.get(Question, item.question_id)
        return question.correct_indexes


async def test_multiple_answers_score_each_right_pick(client):
    material_id = await _material(client)
    quiz = await _quiz(client, material_id=material_id, counts={"multi": 3})
    first, second, third = quiz["items"]
    right = [await _right_options(client, i["id"]) for i in quiz["items"]]
    wrong = [sorted(set(range(4)) - set(r)) for r in right]

    fb = (await _answer(client, quiz["id"], first["id"], selected_indexes=right[0])).json()
    assert (fb["verdict"], fb["score"]) == ("correct", 1.0)
    fb = (await _answer(client, quiz["id"], second["id"], selected_indexes=right[1][:1])).json()
    assert (fb["verdict"], fb["score"]) == ("partially_correct", 0.5)
    assert "Partly right" in fb["explanation"]
    fb = (await _answer(client, quiz["id"], third["id"], selected_indexes=wrong[2])).json()
    assert (fb["verdict"], fb["score"]) == ("wrong", 0.0)

    done = (await client.get(f"/api/v1/quizzes/{quiz['id']}")).json()
    result = done["items"][1]["result"]
    assert result["correct_indexes"] == right[1]
    assert result["selected_indexes"] == right[1][:1]
    options = done["items"][1]["options"]
    assert result["correct_answer"] == "; ".join(options[i] for i in right[1])


async def test_selected_indexes_are_only_for_multiple_answers(client):
    material_id = await _material(client)
    quiz = await _quiz(client, material_id=material_id, count=1)
    response = await _answer(client, quiz["id"], quiz["items"][0]["id"], selected_indexes=[0])
    assert response.status_code == 422


async def test_a_bank_full_of_one_type_still_serves_the_others(client):
    material_id = await _material(client)
    await _quiz(client, material_id=material_id, counts={"mcq": 30})
    quiz = await _quiz(client, material_id=material_id, counts={"mcq": 1, "multi": 2})
    assert sorted(i["type"] for i in quiz["items"]) == ["mcq", "multi", "multi"]


class _Busy:
    """The real fake LLM, except that calls whose prompt mentions `needle`
    fail the first `fails` times, like Gemini when it is overloaded."""

    def __init__(self, inner, fails: int, needle: str = "true_false"):
        self.inner, self.fails, self.needle = inner, fails, needle

    def __getattr__(self, name):
        return getattr(self.inner, name)

    async def generate_structured(self, tier, schema, messages, **kwargs):
        prompt = " ".join(m["content"] for m in messages)
        if self.needle in prompt and self.fails > 0:
            from app.core.errors import AIUnavailable

            self.fails -= 1
            raise AIUnavailable("busy")
        return await self.inner.generate_structured(tier, schema, messages, **kwargs)


async def test_a_busy_ai_is_asked_again(client, monkeypatch):
    monkeypatch.setattr("app.services.quiz_service.RETRY_DELAYS", (0, 0))
    material_id = await _material(client)
    state = client._transport.app.state
    state.llm = _Busy(state.llm, fails=2)
    quiz = await _quiz(client, material_id=material_id, counts={"true_false": 3, "mcq": 1})
    assert sorted(i["type"] for i in quiz["items"]) == ["mcq"] + ["true_false"] * 3


async def test_types_the_ai_could_not_write_are_not_swapped_for_others(client, monkeypatch):
    monkeypatch.setattr("app.services.quiz_service.RETRY_DELAYS", (0, 0))
    material_id = await _material(client)
    await _quiz(client, material_id=material_id, counts={"mcq": 10})  # a bank of mcq
    state = client._transport.app.state
    # Calls about one part of the slides keep failing; the rest work, so only
    # some of the questions get written.
    state.llm = _Busy(state.llm, fails=99, needle="Quicksort partitions")
    response = await client.post(
        "/api/v1/quizzes",
        json={"material_id": material_id, "counts": {"true_false": 3, "mcq": 20}},
    )
    assert response.status_code == 503
    assert "couldn't write all the questions" in response.json()["error"]["message"]
