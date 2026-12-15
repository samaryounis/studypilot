import uuid

from tests.api.helpers import create_course, upload
from tests.factories.files import make_pdf, make_pptx, words


async def test_upload_pdf_is_ingested_and_pages_are_readable(client):
    course_id = await create_course(client)
    content = make_pdf(
        [
            ("Normalization", words(50, "normalization")),
            ("Third Normal Form", "A table is in 3NF when\n" + words(50, "dependency")),
        ]
    )
    response = await upload(client, course_id, "Lecture3.pdf", content)
    assert response.status_code == 202
    material_id = response.json()["material_id"]

    # Background ingestion has finished by the time the test client returns.
    status = (await client.get(f"/api/v1/materials/{material_id}/status")).json()
    assert status == {"status": "ready", "progress_pct": 100, "error_message": None}

    [material] = (await client.get(f"/api/v1/courses/{course_id}/materials")).json()
    assert (material["file_name"], material["page_count"]) == ("Lecture3.pdf", 2)

    page = (await client.get(f"/api/v1/materials/{material_id}/pages/2")).json()
    assert page["title"] == "Third Normal Form"
    assert "3NF" in page["chunks"][0]["text"]
    assert (page["prev"], page["next"]) == (1, None)

    missing = await client.get(f"/api/v1/materials/{material_id}/pages/3")
    assert missing.status_code == 404


async def test_pptx_with_notes(client):
    course_id = await create_course(client)
    content = make_pptx([("Keys", words(45, "key"), "Professor says: exam question")])
    material_id = (await upload(client, course_id, "Keys.pptx", content)).json()["material_id"]

    page = (await client.get(f"/api/v1/materials/{material_id}/pages/1")).json()
    assert [c["source_kind"] for c in page["chunks"]] == ["body", "notes"]


async def test_duplicate_upload_is_rejected(client):
    course_id = await create_course(client)
    content = make_pdf([("A", words(50))])
    assert (await upload(client, course_id, "a.pdf", content)).status_code == 202
    again = await upload(client, course_id, "copy.pdf", content)
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "conflict"


async def test_fake_pdf_is_rejected(client):
    course_id = await create_course(client)
    response = await upload(client, course_id, "virus.pdf", b"MZ not really a pdf")
    assert response.status_code == 422


async def test_upload_to_unknown_course_is_404(client):
    response = await upload(client, str(uuid.uuid4()), "a.pdf", make_pdf([("A", "b")]))
    assert response.status_code == 404


async def test_broken_file_ends_as_failed_with_message(client):
    course_id = await create_course(client)
    # Passes the magic-byte check but cannot be parsed.
    response = await upload(client, course_id, "broken.pdf", b"%PDF-1.7 garbage")
    material_id = response.json()["material_id"]
    status = (await client.get(f"/api/v1/materials/{material_id}/status")).json()
    assert status["status"] == "failed"
    assert status["error_message"] == "Could not open the PDF"
