"""Data containers passed between ingestion steps (plan §9.1)."""

from dataclasses import dataclass, field


@dataclass
class ParsedPage:
    page_number: int  # 1-based, as students say "slide 12"
    title: str | None
    text: str
    source_kind: str = "body"  # "body" or "notes" (PPTX speaker notes)
    has_images: bool = False

    @property
    def word_count(self) -> int:
        return len(self.text.split())


@dataclass
class ParsedDocument:
    pages: list[ParsedPage]
    page_count: int
    metadata: dict = field(default_factory=dict)


@dataclass(frozen=True)
class ChunkingConfig:
    min_words: int = 40  # shorter slides (titles, dividers) merge with the next one
    max_tokens: int = 700  # longer pages are split...
    split_tokens: int = 500  # ...into pieces of about this size
    overlap_tokens: int = 80
    ocr_word_threshold: int = 20  # fewer words + images => probably needs OCR


@dataclass
class ChunkDraft:
    """A chunk before it is saved."""

    chunk_index: int
    page_start: int
    page_end: int
    title: str | None
    section_title: str | None
    text: str
    embedding_text: str
    source_kind: str
    token_count: int
    content_hash: str
    needs_ocr: bool
