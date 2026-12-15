import pytest

from app.core.errors import ValidationFailed
from app.ingestion.parsers.pdf_parser import PdfParser
from app.ingestion.parsers.pptx_parser import PptxParser
from tests.factories.files import make_pdf, make_pptx


def test_pdf_pages_text_and_largest_font_title():
    content = make_pdf([("Normalization", "First normal form\nAtomic values"), ("Joins", "Inner")])
    doc = PdfParser().parse(content, "l.pdf")
    assert doc.page_count == 2
    first = doc.pages[0]
    assert (first.page_number, first.title) == (1, "Normalization")
    assert "Atomic values" in first.text
    assert doc.pages[1].title == "Joins"


def test_pptx_title_body_and_notes():
    content = make_pptx(
        [
            ("Keys", "Primary key\nForeign key", "Explain with an example"),
            ("Joins", "Inner join", None),
        ]
    )
    doc = PptxParser().parse(content, "d.pptx")
    assert doc.page_count == 2
    kinds = [(p.page_number, p.source_kind, p.title) for p in doc.pages]
    assert kinds == [(1, "body", "Keys"), (1, "notes", "Keys"), (2, "body", "Joins")]
    assert "Foreign key" in doc.pages[0].text
    assert "Keys" not in doc.pages[0].text  # title is not repeated in the body
    assert doc.pages[1].text == "Explain with an example"


def test_corrupt_files_raise_validation_failed():
    with pytest.raises(ValidationFailed):
        PdfParser().parse(b"%PDF-broken", "x.pdf")
    with pytest.raises(ValidationFailed):
        PptxParser().parse(b"PK\x03\x04broken", "x.pptx")


def test_pdf_title_skips_formulas_and_bullets_and_low_lines():
    import pymupdf

    doc = pymupdf.open()
    formula = doc.new_page()  # page height 842: top 30% is y <= 252
    formula.insert_text((72, 60), "2T(n/2) + c", fontsize=40)
    formula.insert_text((72, 120), "- bullet point text", fontsize=40)
    formula.insert_text((72, 600), "Big text far down the page", fontsize=60)
    titled = doc.new_page()
    titled.insert_text((72, 60), "Master theorem", fontsize=32)
    titled.insert_text((72, 120), "Recurrence Examples Below", fontsize=32)
    content = doc.tobytes()

    parsed = PdfParser().parse(content, "x.pdf")
    assert parsed.pages[0].title is None
    assert parsed.pages[1].title == "Master theorem"  # same size: topmost wins
