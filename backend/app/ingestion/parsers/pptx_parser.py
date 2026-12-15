"""Everything PowerPoint-specific lives here. Speaker notes become a separate
page entry (source_kind="notes") with the same slide number."""

import io

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

from app.core.errors import ValidationFailed
from app.ingestion.parsers.base import DocumentParser
from app.ingestion.types import ParsedDocument, ParsedPage
from app.ingestion.validators import PPTX_MIME


class PptxParser(DocumentParser):
    mime_type = PPTX_MIME

    def parse(self, content: bytes, file_name: str) -> ParsedDocument:
        try:
            deck = Presentation(io.BytesIO(content))
        except Exception as exc:
            raise ValidationFailed("Could not open the PowerPoint file") from exc

        pages: list[ParsedPage] = []
        for number, slide in enumerate(deck.slides, start=1):
            title = self._slide_title(slide)
            pages.append(
                ParsedPage(
                    page_number=number,
                    title=title,
                    text=self._slide_body(slide),
                    has_images=any(s.shape_type == MSO_SHAPE_TYPE.PICTURE for s in slide.shapes),
                )
            )
            notes = self._slide_notes(slide)
            if notes:
                pages.append(
                    ParsedPage(page_number=number, title=title, text=notes, source_kind="notes")
                )
        return ParsedDocument(pages=pages, page_count=len(deck.slides))

    @staticmethod
    def _slide_title(slide) -> str | None:
        shape = slide.shapes.title
        if shape is not None and shape.has_text_frame and shape.text_frame.text.strip():
            return shape.text_frame.text.strip()[:200]
        return None

    @staticmethod
    def _slide_body(slide) -> str:
        parts: list[str] = []
        title_shape = slide.shapes.title
        for shape in slide.shapes:
            if title_shape is not None and shape.shape_id == title_shape.shape_id:
                continue
            if shape.has_text_frame:
                text = shape.text_frame.text.strip()
                if text:
                    parts.append(text)
            elif shape.has_table:
                for row in shape.table.rows:
                    cells = [c.text.strip() for c in row.cells]
                    if any(cells):
                        parts.append(" | ".join(cells))
        return "\n".join(parts)

    @staticmethod
    def _slide_notes(slide) -> str:
        if not slide.has_notes_slide:
            return ""
        frame = slide.notes_slide.notes_text_frame
        return frame.text.strip() if frame is not None else ""
