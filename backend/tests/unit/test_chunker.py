from app.ingestion.chunker import Chunker, estimate_tokens
from app.ingestion.types import ChunkingConfig, ParsedDocument, ParsedPage
from tests.factories.files import words


def _doc(*pages: ParsedPage) -> ParsedDocument:
    return ParsedDocument(pages=list(pages), page_count=max(p.page_number for p in pages))


def _page(n: int, text: str, title: str | None = None, **kw) -> ParsedPage:
    return ParsedPage(page_number=n, title=title, text=text, **kw)


def test_one_slide_is_one_chunk():
    doc = _doc(_page(1, words(50), "Intro"), _page(2, words(60), "Keys"))
    chunks = Chunker().build_chunks(doc, "Databases", "L1.pdf")
    assert [(c.page_start, c.page_end, c.title) for c in chunks] == [
        (1, 1, "Intro"),
        (2, 2, "Keys"),
    ]
    assert [c.chunk_index for c in chunks] == [0, 1]


def test_short_title_slide_merges_with_next():
    doc = _doc(_page(1, "Lecture 3", "Normalization"), _page(2, words(50), "First Normal Form"))
    [chunk] = Chunker().build_chunks(doc, "Databases", "L3.pdf")
    assert (chunk.page_start, chunk.page_end) == (1, 2)
    assert chunk.title == "First Normal Form"
    assert chunk.section_title == "Normalization"


def test_short_last_slide_joins_previous_group():
    doc = _doc(_page(1, words(50), "Main"), _page(2, "Questions?", "End"))
    [chunk] = Chunker().build_chunks(doc, "C", "f.pdf")
    assert (chunk.page_start, chunk.page_end) == (1, 2)


def test_long_page_is_split_and_keeps_its_page_number():
    config = ChunkingConfig(max_tokens=100, split_tokens=50, overlap_tokens=10)
    doc = _doc(_page(7, words(400, "data"), "Long"))
    chunks = Chunker().build_chunks(doc, "C", "f.pdf", config)
    assert len(chunks) > 1
    assert all(c.page_start == c.page_end == 7 for c in chunks)
    assert all(c.token_count <= 60 for c in chunks)


def test_embedding_text_has_context_header_but_text_does_not():
    doc = _doc(_page(12, words(50, "3NF"), "Third Normal Form"))
    [chunk] = Chunker().build_chunks(doc, "Databases", "Lecture3.pptx")
    assert chunk.embedding_text.startswith(
        "Course: Databases | File: Lecture3.pptx | Slide 12 | Title: Third Normal Form"
    )
    assert "Course:" not in chunk.text


def test_pdf_uses_page_and_ranges_in_header():
    doc = _doc(_page(1, "Title only", "T"), _page(2, words(50), "Body"))
    [chunk] = Chunker().build_chunks(doc, "C", "notes.pdf")
    assert "| Pages 1-2 |" in chunk.embedding_text


def test_notes_become_their_own_chunk_after_their_slide():
    doc = _doc(
        _page(1, words(50), "Keys"),
        _page(1, words(45, "note"), "Keys", source_kind="notes"),
        _page(2, words(50), "Joins"),
    )
    chunks = Chunker().build_chunks(doc, "C", "d.pptx")
    assert [(c.page_start, c.source_kind) for c in chunks] == [
        (1, "body"),
        (1, "notes"),
        (2, "body"),
    ]


def test_image_only_page_is_flagged_for_ocr_and_empty_pages_skipped():
    doc = _doc(
        _page(1, "Diagram", "Architecture", has_images=True),
        _page(2, words(50), "Details"),
        _page(3, "", None),
    )
    chunks = Chunker().build_chunks(doc, "C", "f.pdf")
    assert chunks[0].needs_ocr is True


def test_hash_changes_with_content_only():
    doc = _doc(_page(1, words(50), "A"))
    a = Chunker().build_chunks(doc, "C", "f.pdf")[0]
    b = Chunker().build_chunks(doc, "C", "f.pdf")[0]
    assert a.content_hash == b.content_hash
    c = Chunker().build_chunks(_doc(_page(1, words(51), "A")), "C", "f.pdf")[0]
    assert c.content_hash != a.content_hash


def test_estimate_tokens():
    assert estimate_tokens("") == 0
    assert estimate_tokens("abcd") == 1
    assert estimate_tokens("abcde") == 2


def test_merged_the_end_slide_does_not_become_the_title():
    doc = _doc(_page(32, words(80), "Worst-Case Complexity"), _page(33, "The End", "The End"))
    [chunk] = Chunker().build_chunks(doc, "C", "f.pdf")
    assert chunk.title == "Worst-Case Complexity"
    assert chunk.section_title is None


def test_untitled_formula_slide_inherits_the_nearest_heading():
    doc = _doc(
        _page(12, words(50), "Solving Recurrences"),
        _page(13, words(50, "s(n)"), None),
        _page(14, words(50, "T(n)"), None),
        _page(15, words(50), "Master theorem"),
    )
    chunks = Chunker().build_chunks(doc, "C", "f.pdf")
    assert [(c.title, c.section_title) for c in chunks] == [
        ("Solving Recurrences", None),
        (None, "Solving Recurrences"),
        (None, "Solving Recurrences"),
        ("Master theorem", None),
    ]
