from app.ingestion.cleaner import TextCleaner
from app.ingestion.types import ParsedDocument, ParsedPage


def _doc(texts: list[str]) -> ParsedDocument:
    pages = [ParsedPage(page_number=i + 1, title=None, text=t) for i, t in enumerate(texts)]
    return ParsedDocument(pages=pages, page_count=len(pages))


def test_removes_headers_footers_and_page_numbers():
    texts = [f"CS201 Databases\nTopic {i} content\n{i}" for i in range(1, 6)]
    cleaned = TextCleaner().clean(_doc(texts))
    assert [p.text for p in cleaned.pages] == [f"Topic {i} content" for i in range(1, 6)]


def test_keeps_lines_that_repeat_on_few_pages():
    texts = ["Normalization", "Normalization", "Joins", "Indexes", "Transactions"]
    cleaned = TextCleaner().clean(_doc(texts))
    assert cleaned.pages[0].text == "Normalization"


def test_short_documents_keep_repeated_lines():
    # With fewer than 4 pages, "repeats on most pages" is not meaningful.
    cleaned = TextCleaner().clean(_doc(["Same line", "Same line"]))
    assert cleaned.pages[0].text == "Same line"


def test_normalize_collapses_whitespace_and_keeps_arabic_diacritics():
    text = "  قاعِدة   البيانات \r\n\n\n\nnext\u00a0 line "
    assert TextCleaner.normalize(text) == "قاعِدة البيانات\n\nnext line"


def test_notes_are_not_treated_as_headers():
    pages = [ParsedPage(page_number=i, title=None, text="Remember this") for i in range(1, 6)]
    pages.append(ParsedPage(page_number=1, title=None, text="Remember this", source_kind="notes"))
    cleaned = TextCleaner().clean(ParsedDocument(pages=pages, page_count=5))
    assert cleaned.pages[-1].text == "Remember this"
