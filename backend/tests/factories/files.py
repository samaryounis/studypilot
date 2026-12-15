"""Build small real PDF and PPTX files in memory for tests."""

import io

import pymupdf
from pptx import Presentation


def make_pdf(pages: list[tuple[str, str]]) -> bytes:
    """pages: (title, body). Title is drawn bigger, like a slide title."""
    doc = pymupdf.open()
    for title, body in pages:
        page = doc.new_page()
        page.insert_text((72, 72), title, fontsize=24)
        y = 120
        for line in _wrap(body):
            page.insert_text((72, y), line, fontsize=11)
            y += 16
    data = doc.tobytes()
    doc.close()
    return data


def _wrap(body: str, per_line: int = 8) -> list[str]:
    """Short lines, so text never runs off the page (where PDF readers drop it)."""
    lines = []
    for paragraph in body.split("\n"):
        ws = paragraph.split()
        lines += [" ".join(ws[i : i + per_line]) for i in range(0, len(ws), per_line)] or [""]
    return lines


def make_pptx(slides: list[tuple[str, str, str | None]]) -> bytes:
    """slides: (title, body, notes or None)."""
    deck = Presentation()
    layout = deck.slide_layouts[1]  # "Title and Content"
    for title, body, notes in slides:
        slide = deck.slides.add_slide(layout)
        slide.shapes.title.text = title
        slide.placeholders[1].text = body
        if notes:
            slide.notes_slide.notes_text_frame.text = notes
    buffer = io.BytesIO()
    deck.save(buffer)
    return buffer.getvalue()


def words(n: int, word: str = "lorem") -> str:
    return " ".join([word] * n)
