import uuid

from sqlalchemy import func, select, update

from app.db.models import Chunk
from app.db.session import session_scope
from tests.api.helpers import create_course, upload
from tests.factories.files import make_pdf, make_pptx, words

SLIDES = [
    ("Databases Course", "Lecture 3"),
    ("Normalization", "Normalization removes duplicate data.\n" + words(45, "redundancy")),
    ("Primary Keys", "A primary key identifies each row.\n" + words(45, "identifier")),
    ("Third Normal Form", "3NF: no transitive dependency on the key.\n" + words(45, "transitive")),
    ("SQL Joins", "INNER JOIN returns matching rows.\n" + words(45, "join")),
]


async def _setup(client) -> tuple[str, str]:
    course_id = await create_course(client)
    response = await upload(client, course_id, "Lecture3.pdf", make_pdf(SLIDES))
    return course_id, response.json()["material_id"]


async def _search(client, query: str, **extra) -> list[dict]:
    response = await client.post("/api/v1/search", json={"query": query, **extra})
    assert response.status_code == 200, response.text
    return response.json()["results"]


async def test_search_term_returns_the_right_slide(client):
    await _setup(client)
    [top, *_] = await _search(client, "3NF")
    assert (top["file_name"], top["page_start"], top["title"]) == (
        "Lecture3.pdf",
        4,
        "Third Normal Form",
    )
    assert top["keyword_rank"] == 1
    assert "transitive dependency" in top["snippet"]


async def test_question_finds_slide_by_both_searches(client):
    await _setup(client)
    top = (await _search(client, "What does INNER JOIN return?"))[0]
    assert top["title"] == "SQL Joins"
    assert top["vector_score"] is not None and top["keyword_rank"] is not None


async def test_title_slide_merged_into_next(client):
    await _setup(client)
    top = (await _search(client, "duplicate data"))[0]
    # Slide 1 (title only) was merged with slide 2.
    assert (top["page_start"], top["page_end"]) == (1, 2)


async def test_arabic_content_is_searchable(client):
    course_id = await create_course(client, "قواعد البيانات")
    content = make_pptx(
        [
            ("التطبيع", "التطبيع يقلل تكرار البيانات " + words(45, "جدول"), None),
            ("المفاتيح", "المفتاح الأساسي يميز كل صف " + words(45, "مفتاح"), None),
        ]
    )
    await upload(client, course_id, "محاضرة.pptx", content)
    top = (await _search(client, "ما هو المفتاح الأساسي؟"))[0]
    assert (top["file_name"], top["page_start"]) == ("محاضرة.pptx", 2)


async def test_filters_by_course_and_material(client):
    course_id, material_id = await _setup(client)
    other_course = await create_course(client, "Networks")
    await upload(client, other_course, "tcp.pdf", make_pdf([("TCP", words(50, "join"))]))

    in_course = await _search(client, "join", course_id=course_id)
    assert {r["file_name"] for r in in_course} == {"Lecture3.pdf"}

    in_material = await _search(client, "join", material_id=material_id)
    assert {r["material_id"] for r in in_material} == {material_id}

    everywhere = await _search(client, "join")
    assert {r["file_name"] for r in everywhere} == {"Lecture3.pdf", "tcp.pdf"}


async def test_course_not_mine_is_404(client):
    await _setup(client)
    response = await client.post(
        "/api/v1/search", json={"query": "join", "course_id": str(uuid.uuid4())}
    )
    assert response.status_code == 404


async def test_no_match_returns_empty_keyword_results(client):
    await _setup(client)
    results = await _search(client, "photosynthesis chlorophyll")
    assert all(r["keyword_rank"] is None for r in results)


async def test_reingesting_keeps_unchanged_embeddings(client):
    _, material_id = await _setup(client)
    state = client._transport.app.state
    # Mark the stored embeddings; a re-run must not recompute unchanged chunks.
    async with session_scope(state.session_factory) as session:
        await session.execute(update(Chunk).values(embedding_model="marker"))
        count = await session.scalar(select(func.count()).select_from(Chunk))

    await state.pipeline.run(uuid.UUID(material_id))

    async with state.session_factory() as session:
        models = list(await session.scalars(select(Chunk.embedding_model)))
    assert len(models) == count
    assert set(models) == {"marker"}
    status = (await client.get(f"/api/v1/materials/{material_id}/status")).json()
    assert status["status"] == "ready"
