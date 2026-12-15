"""The single place that lists supported formats."""

from app.core.errors import ValidationFailed
from app.ingestion.parsers.base import DocumentParser
from app.ingestion.parsers.pdf_parser import PdfParser
from app.ingestion.parsers.pptx_parser import PptxParser


class ParserRegistry:
    def __init__(self, parsers: list[DocumentParser] | None = None):
        self.parsers = parsers or [PdfParser(), PptxParser()]

    def get_parser(self, mime: str, file_name: str) -> DocumentParser:
        for parser in self.parsers:
            if parser.supports(mime):
                return parser
        raise ValidationFailed(f"No parser for {file_name} ({mime})")
