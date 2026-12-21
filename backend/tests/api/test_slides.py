"""The real slides (PDFs, and PowerPoint files turned into PDFs) and each
student's own notes on them."""

import shutil
import uuid

import pytest

from app.ingestion.slide_converter import pptx_to_pdf
from tests.api.helpers import create_course, upload
from tests.factories.files import make_pdf, make_pptx, words

PDF_SLIDES = [("Sorting", "Sorting puts items in order. " + words(30)), ("Heaps", words(30))]
PPTX_SLIDES = [
    ("Sorting", "Sorting puts items in order. " + words(30), None),
    ("Heaps", words(30), None),
]


def _state(client):
    return client._transport.app.state


async def _file(client, name, content):
    course_id = await create_course(client, "Algorithms")
    return (await upload(client, course_id, name, content)).json()["material_id"]


async def test_a_pdf_is_shown_as_it_was_uploaded(client):
    content = make_pdf(PDF_SLIDES)
    material_id = await _file(client, "L1.pdf", content)
    view = (await client.get(f"/api/v1/materials/{material_id}/view")).json()
    assert view["status"] == "ready"
    assert view["page_count"] == 2
    assert view["file_name"] == "L1.pdf"
    response = await client.get(f"/api/v1/materials/{material_id}/file")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["cache-control"] == "private, max-age=3600"
    assert response.content == content


async def test_a_pptx_is_turned_into_a_pdf_when_first_opened(client, monkeypatch):
    async def fake_convert(content: bytes) -> bytes:
        return b"%PDF-1.7 made from pptx"

    monkeypatch.setattr("app.jobs.slide_view.pptx_to_pdf", fake_convert)
    monkeypatch.setattr("app.api.v1.slides.converter_available", lambda: True)
    material_id = await _file(client, "L2.pptx", make_pptx(PPTX_SLIDES))
    assert (await client.get(f"/api/v1/materials/{material_id}/file")).status_code == 404

    monkeypatch.setattr(_state(client).settings, "make_slide_views", True)
    first = (await client.get(f"/api/v1/materials/{material_id}/view")).json()
    assert first["status"] == "preparing"  # converted right after this answer
    assert (await client.get(f"/api/v1/materials/{material_id}/view")).json()["status"] == "ready"
    response = await client.get(f"/api/v1/materials/{material_id}/file")
    assert response.content == b"%PDF-1.7 made from pptx"


async def test_without_a_converter_a_pptx_shows_text(client):
    material_id = await _file(client, "L2.pptx", make_pptx(PPTX_SLIDES))
    view = (await client.get(f"/api/v1/materials/{material_id}/view")).json()
    assert view["status"] == "unavailable"


async def test_notes_are_saved_per_slide_and_cleared_when_empty(client):
    material_id = await _file(client, "L1.pdf", make_pdf(PDF_SLIDES))
    url = f"/api/v1/materials/{material_id}/notes"
    drawing = {
        "strokes": [
            {"tool": "pen", "color": "#e11d48", "width": 0.004, "points": [[0.1, 0.2], [0.3, 0.4]]}
        ],
        "notes": [{"x": 0.5, "y": 0.5, "text": "مهم للامتحان", "color": "#2563eb"}],
    }
    assert (await client.put(f"{url}/2", json=drawing)).status_code == 204
    assert (await client.get(url)).json() == [{"page": 2, **drawing}]

    assert (await client.put(f"{url}/2", json={"strokes": [], "notes": []})).status_code == 204
    assert (await client.get(url)).json() == []


async def test_bad_notes_are_refused(client):
    material_id = await _file(client, "L1.pdf", make_pdf(PDF_SLIDES))
    url = f"/api/v1/materials/{material_id}/notes"
    off_slide = {"notes": [{"x": 1.5, "y": 0.5, "text": "x", "color": "#000000"}]}
    assert (await client.put(f"{url}/1", json=off_slide)).status_code == 422
    assert (await client.put(f"{url}/9", json={})).status_code == 404  # no slide 9
    unknown = f"/api/v1/materials/{uuid.uuid4()}/notes"
    assert (await client.get(unknown)).status_code == 404


@pytest.mark.skipif(shutil.which("soffice") is None, reason="LibreOffice is not installed")
async def test_libreoffice_turns_a_pptx_into_a_pdf_with_every_slide():
    import pymupdf

    pdf = await pptx_to_pdf(make_pptx(PPTX_SLIDES))
    assert pdf.startswith(b"%PDF")
    assert pymupdf.open(stream=pdf, filetype="pdf").page_count == 2
