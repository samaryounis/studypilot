"""Everything PDF-specific lives here."""

import re

import pymupdf

from app.core.errors import ValidationFailed
from app.ingestion.parsers.base import DocumentParser
from app.ingestion.symbol_font import decode_span
from app.ingestion.types import ParsedDocument, ParsedPage
from app.ingestion.validators import PDF_MIME

TITLE_TOP_FRACTION = 0.3  # titles sit in the top part of a slide
_WORD = re.compile(r"[^\W\d_]{3,}")  # a real word: 3+ letters in a row
_BULLETS = ("•", "▪", "◦", "-", "–", "o ", "*")


class PdfParser(DocumentParser):
    mime_type = PDF_MIME

    def parse(self, content: bytes, file_name: str) -> ParsedDocument:
        try:
            doc = pymupdf.open(stream=content, filetype="pdf")
        except Exception as exc:
            raise ValidationFailed("Could not open the PDF") from exc
        with doc:
            if doc.needs_pass:
                raise ValidationFailed("Password-protected PDFs are not supported")
            pages = [
                ParsedPage(
                    page_number=i + 1,
                    title=self._page_title(page),
                    text=self._page_text(page),
                    has_images=self._has_images(page),
                )
                for i, page in enumerate(doc)
            ]
            return ParsedDocument(pages=pages, page_count=doc.page_count)

    @staticmethod
    def _lines(page: pymupdf.Page) -> list[tuple[str, float, float, list[str]]]:
        """Every text line in reading order as (text, size, top_y, fonts),
        with symbol-font glyphs decoded."""
        lines = []
        for block in page.get_text("dict", sort=True)["blocks"]:
            for line in block.get("lines", []):
                spans = line["spans"]
                text = "".join(decode_span(s["text"], s["font"]) for s in spans).strip()
                if text:
                    size = max(s["size"] for s in spans)
                    lines.append((text, size, line["bbox"][1], [s["font"] for s in spans]))
        return lines

    def _page_text(self, page: pymupdf.Page) -> str:
        return "\n".join(text for text, _, _, _ in self._lines(page))

    def _page_title(self, page: pymupdf.Page) -> str | None:
        """The slide title: the biggest readable line in the top part of the
        page (topmost wins a tie). Bullets, formula fragments and symbol-font
        lines are never titles; a page with only those has no title."""
        top_limit = page.rect.height * TITLE_TOP_FRACTION
        candidates = [
            (size, -y, text)
            for text, size, y, fonts in self._lines(page)
            if y <= top_limit
            and _WORD.search(text)
            and not text.startswith(_BULLETS)
            and not any("symbol" in f.lower() or "wingding" in f.lower() for f in fonts)
        ]
        if not candidates:
            return None
        return max(candidates)[2][:200]

    @staticmethod
    def _has_images(page: pymupdf.Page) -> bool:
        return bool(page.get_images(full=False))
