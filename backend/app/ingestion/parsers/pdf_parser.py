"""Everything PDF-specific lives here."""

import pymupdf

from app.core.errors import ValidationFailed
from app.ingestion.parsers.base import DocumentParser
from app.ingestion.types import ParsedDocument, ParsedPage
from app.ingestion.validators import PDF_MIME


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
    def _page_text(page: pymupdf.Page) -> str:
        # Text blocks in reading order (top-to-bottom, left-to-right).
        blocks = page.get_text("blocks", sort=True)
        return "\n".join(b[4].strip() for b in blocks if b[6] == 0 and b[4].strip())

    @staticmethod
    def _page_title(page: pymupdf.Page) -> str | None:
        """The line with the largest font is usually the slide title."""
        best_size, best_text = 0.0, None
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                text = "".join(span["text"] for span in line["spans"]).strip()
                size = max((span["size"] for span in line["spans"]), default=0)
                if text and size > best_size:
                    best_size, best_text = size, text
        return best_text[:200] if best_text else None

    @staticmethod
    def _has_images(page: pymupdf.Page) -> bool:
        return bool(page.get_images(full=False))
