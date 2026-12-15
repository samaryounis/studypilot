"""Text cleanup (plan §9.5): Unicode normalization, whitespace, and removal of
headers/footers that repeat on most pages."""

import re
import unicodedata
from collections import Counter
from dataclasses import replace

from app.ingestion.types import ParsedDocument, ParsedPage

_SPACES = re.compile(r"[ \t ]+")
_BLANK_LINES = re.compile(r"\n{3,}")
_PAGE_NUMBER = re.compile(r"^\s*(page\s*)?\d{1,4}(\s*(/|of)\s*\d{1,4})?\s*$", re.IGNORECASE)


class TextCleaner:
    def __init__(self, repeat_threshold: float = 0.6, min_pages_for_repeats: int = 4):
        self.repeat_threshold = repeat_threshold
        self.min_pages_for_repeats = min_pages_for_repeats

    def clean(self, doc: ParsedDocument) -> ParsedDocument:
        pages = [replace(p, text=self.normalize(p.text)) for p in doc.pages]
        body = [p for p in pages if p.source_kind == "body"]
        repeated = self.find_repeated_lines(body, self.repeat_threshold)
        cleaned = [
            replace(
                p,
                text=self.strip_lines(p.text, repeated) if p.source_kind == "body" else p.text,
                title=self.normalize(p.title) if p.title else None,
            )
            for p in pages
        ]
        return replace(doc, pages=cleaned)

    @staticmethod
    def normalize(text: str) -> str:
        # NFKC folds look-alike characters; it keeps Arabic letters and diacritics.
        text = unicodedata.normalize("NFKC", text).replace("\r\n", "\n").replace("\r", "\n")
        lines = [_SPACES.sub(" ", line).strip() for line in text.split("\n")]
        return _BLANK_LINES.sub("\n\n", "\n".join(lines)).strip()

    def find_repeated_lines(self, pages: list[ParsedPage], threshold: float = 0.6) -> set[str]:
        """Lines on more than `threshold` of pages are headers/footers. Page
        numbers ("12", "Page 3 of 40") are always treated as noise."""
        if len(pages) < self.min_pages_for_repeats:
            return set()
        counts: Counter[str] = Counter()
        for page in pages:
            counts.update({line for line in page.text.split("\n") if line})
        limit = threshold * len(pages)
        return {line for line, n in counts.items() if n > limit}

    @staticmethod
    def strip_lines(text: str, lines: set[str]) -> str:
        kept = [
            line for line in text.split("\n") if line not in lines and not _PAGE_NUMBER.match(line)
        ]
        return _BLANK_LINES.sub("\n\n", "\n".join(kept)).strip()
