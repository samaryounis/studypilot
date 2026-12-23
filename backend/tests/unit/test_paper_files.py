"""Past paper pages: checked by their bytes, big photos made smaller, the
PDF's own text kept for the AI."""

import pymupdf
import pytest

from app.core.errors import ValidationFailed
from app.ingestion import paper_files
from app.ingestion.paper_files import JPEG, PDF, PNG, WEBP, prepare_files, sniff, text_layer
from tests.factories.files import make_pdf


def _photo(width: int, height: int, *, alpha: bool = False, gray: bool = False) -> bytes:
    space = pymupdf.csGRAY if gray else pymupdf.csRGB
    pix = pymupdf.Pixmap(space, pymupdf.IRect(0, 0, width, height), alpha)
    pix.clear_with(200)
    return pix.tobytes("png")


def _size(content: bytes) -> tuple[int, int]:
    pix = pymupdf.Pixmap(content)
    return pix.width, pix.height


def test_files_are_known_by_their_bytes_not_their_names():
    assert sniff(make_pdf([("Final", "1. Which sort is stable?")])) == PDF
    assert sniff(_photo(10, 10)) == PNG
    assert sniff(b"\xff\xd8\xff\xe0" + b"\x00" * 20) == JPEG
    assert sniff(b"RIFF\x10\x00\x00\x00WEBPVP8 " + b"\x00" * 20) == WEBP
    assert sniff(b"\x00\x00\x00\x18ftypheic" + b"\x00" * 20) == "image/heic"
    assert sniff(b"PK\x03\x04 a zip, not a page") is None


def test_a_pdf_goes_as_it_is_and_keeps_its_text():
    pdf = make_pdf([("Final exam", "1. Which sort is stable? a) Quick b) Merge"), ("Part II", "")])
    [f] = prepare_files([pdf])
    assert (f.mime, f.pages, f.content) == (PDF, 2, pdf)
    text = text_layer([f])
    assert text.startswith("--- page 1 ---") and "Which sort is stable?" in text


def test_a_scan_has_no_text_layer():
    assert text_layer(prepare_files([_photo(800, 1000)])) == ""


def test_big_photos_are_made_smaller_and_small_ones_kept():
    small = _photo(600, 800)
    big = _photo(3000, 4000, alpha=True)
    gray = _photo(2400, 1200, gray=True)
    kept, resized, from_gray = prepare_files([small, big, gray])
    assert (kept.mime, kept.content) == (PNG, small)
    assert resized.mime == JPEG and _size(resized.content) == (1500, 2000)
    assert from_gray.mime == JPEG and _size(from_gray.content) == (2000, 1000)


def test_a_big_scanned_pdf_is_sent_as_page_photos(monkeypatch):
    monkeypatch.setattr(paper_files, "BIG_PDF", 100)  # any real PDF is "big" now
    pages = prepare_files([make_pdf([("Page 1", "a"), ("Page 2", "b"), ("Page 3", "c")])])
    assert [p.mime for p in pages] == [JPEG] * 3 and all(p.pages == 1 for p in pages)


def test_photos_that_cant_be_resized_here_go_as_they_are():
    webp = b"RIFF\x10\x00\x00\x00WEBPVP8 " + b"\x00" * 20
    [f] = prepare_files([webp])
    assert (f.mime, f.content) == (WEBP, webp)


@pytest.mark.parametrize(
    "files, message",
    [
        ([], "Choose the exam's PDF"),
        ([b"just some text"], paper_files.UNSUPPORTED),
        ([b""], "empty"),
        ([_photo(20, 20)] * (paper_files.MAX_FILES + 1), paper_files.TOO_MANY_FILES),
        ([b"%PDF-1.7 broken"], "can't be opened"),
        ([_photo(20, 20)] * 2 + [make_pdf([("p", "x")] * 29)], paper_files.TOO_MANY_PAGES),
    ],
)
def test_bad_uploads_are_refused_with_a_reason(files, message):
    with pytest.raises(ValidationFailed) as error:
        prepare_files(files)
    assert message in error.value.message
