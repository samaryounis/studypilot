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


class _FlakyEmbedder:
    """Fails the first call, then behaves like the real (fake) embedder."""

    def __init__(self, inner):
        self.inner, self.calls = inner, 0

    def __getattr__(self, name):
        return getattr(self.inner, name)

    async def embed_documents(self, texts):
        self.calls += 1
        if self.calls == 1:
            from app.core.errors import AIUnavailable

            raise AIUnavailable("busy")
        return await self.inner.embed_documents(texts)


async def test_failed_file_can_be_retried(client):
    pipeline = client._transport.app.state.pipeline
    pipeline.embedder = _FlakyEmbedder(pipeline.embedder)
    course_id = await create_course(client)
    material_id = (await upload(client, course_id, "a.pdf", make_pdf([("A", words(50))]))).json()[
        "material_id"
    ]
    status = (await client.get(f"/api/v1/materials/{material_id}/status")).json()
    assert status["status"] == "failed"

    response = await client.post(f"/api/v1/materials/{material_id}/retry")
    assert response.status_code == 202
    status = (await client.get(f"/api/v1/materials/{material_id}/status")).json()
    assert status["status"] == "ready"
    assert status["error_message"] is None


async def test_only_failed_files_can_be_retried(client):
    course_id = await create_course(client)
    material_id = (await upload(client, course_id, "a.pdf", make_pdf([("A", words(50))]))).json()[
        "material_id"
    ]
    response = await client.post(f"/api/v1/materials/{material_id}/retry")
    assert response.status_code == 409


async def test_deleted_file_disappears_and_can_be_uploaded_again(client):
    course_id = await create_course(client)
    content = make_pdf([("A", words(50))])
    material_id = (await upload(client, course_id, "a.pdf", content)).json()["material_id"]

    assert (await client.delete(f"/api/v1/materials/{material_id}")).status_code == 204
    listed = (await client.get(f"/api/v1/courses/{course_id}/materials")).json()
    assert listed == []
    assert (await client.get(f"/api/v1/materials/{material_id}/status")).status_code == 404
    assert (await upload(client, course_id, "a.pdf", content)).status_code == 202


async def test_delete_unknown_file_is_404(client):
    response = await client.delete(f"/api/v1/materials/{uuid.uuid4()}")
    assert response.status_code == 404
