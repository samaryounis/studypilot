from abc import ABC, abstractmethod

from app.ingestion.types import ParsedDocument


class DocumentParser(ABC):
    """Contract every file format implements, so new formats (DOCX later)
    plug in without touching the pipeline."""

    mime_type: str

    def supports(self, mime: str) -> bool:
        return mime == self.mime_type

    @abstractmethod
    def parse(self, content: bytes, file_name: str) -> ParsedDocument: ...
