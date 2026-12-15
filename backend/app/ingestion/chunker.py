"""Turn cleaned pages into chunks (plan §9.6, spec §5.2.1 step 3-4).

One slide = one chunk, because students and citations think in slides.
Short slides (titles, dividers) merge with the next slide; very long pages are
split, and every piece keeps its page number.
"""

import hashlib
import math
from pathlib import PurePath

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.ingestion.types import ChunkDraft, ChunkingConfig, ParsedDocument, ParsedPage

CHARS_PER_TOKEN = 4  # rough average for English; good enough for budgeting


def estimate_tokens(text: str) -> int:
    return max(1, math.ceil(len(text) / CHARS_PER_TOKEN)) if text else 0


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class Chunker:
    def build_chunks(
        self,
        doc: ParsedDocument,
        course_name: str,
        file_name: str,
        config: ChunkingConfig | None = None,
    ) -> list[ChunkDraft]:
        config = config or ChunkingConfig()
        unit = "Slide" if PurePath(file_name).suffix.lower() == ".pptx" else "Page"

        body = [p for p in doc.pages if p.source_kind == "body"]
        notes = [p for p in doc.pages if p.source_kind == "notes"]
        # Body groups first, then each slide's notes, both in page order.
        groups = self._merge_short(body, config.min_words) + [[n] for n in notes]
        groups.sort(key=lambda g: (g[0].page_number, g[0].source_kind != "body"))

        drafts: list[ChunkDraft] = []
        heading: str | None = None  # nearest title seen so far, in page order
        for group in groups:
            text = "\n\n".join(p.text for p in group if p.text).strip()
            if not text:
                continue  # nothing searchable (e.g. image-only page)
            first, last = group[0], group[-1]
            # The title comes from the slide with the most content, so a merged
            # "The End" or title slide never names the chunk.
            main = max(group, key=lambda p: p.word_count)
            title = main.title or next((p.title for p in group if p.title), None)
            # Section heading: a divider merged in before the main slide (e.g. a
            # "Normalization" title slide), or, for a slide without a title
            # (formula-only), the nearest title before it.
            before_main = group[: group.index(main)]
            section_title = next((p.title for p in before_main if p.title), None)
            if title is None:
                section_title = section_title or heading
            if section_title == title:
                section_title = None
            if first.source_kind == "body":
                heading = title or heading
            needs_ocr = any(
                p.has_images and p.word_count < config.ocr_word_threshold for p in group
            )
            for piece in self._split_long(text, config):
                embedding_text = self._embedding_text(
                    course_name, file_name, unit, first.page_number, last.page_number, title, piece
                )
                drafts.append(
                    ChunkDraft(
                        chunk_index=len(drafts),
                        page_start=first.page_number,
                        page_end=last.page_number,
                        title=title,
                        section_title=section_title,
                        text=piece,
                        embedding_text=embedding_text,
                        source_kind=first.source_kind,
                        token_count=estimate_tokens(piece),
                        content_hash=content_hash(embedding_text),
                        needs_ocr=needs_ocr,
                    )
                )
        return drafts

    @staticmethod
    def _merge_short(pages: list[ParsedPage], min_words: int) -> list[list[ParsedPage]]:
        """A page under `min_words` joins the following page(s) until the group
        is long enough. A short last page joins the group before it."""
        groups: list[list[ParsedPage]] = []
        current: list[ParsedPage] = []
        for page in pages:
            current.append(page)
            if sum(p.word_count for p in current) >= min_words:
                groups.append(current)
                current = []
        if current:
            if groups:
                groups[-1].extend(current)
            else:
                groups.append(current)
        return groups

    @staticmethod
    def _split_long(text: str, config: ChunkingConfig) -> list[str]:
        if estimate_tokens(text) <= config.max_tokens:
            return [text]
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=config.split_tokens * CHARS_PER_TOKEN,
            chunk_overlap=config.overlap_tokens * CHARS_PER_TOKEN,
        )
        return splitter.split_text(text)

    @staticmethod
    def _embedding_text(
        course: str,
        file_name: str,
        unit: str,
        page_start: int,
        page_end: int,
        title: str | None,
        text: str,
    ) -> str:
        """Context header + text. Only embedded, never shown to the student; it
        makes searches like "3NF" land on the right slide."""
        pages = (
            f"{unit} {page_start}" if page_start == page_end else f"{unit}s {page_start}-{page_end}"
        )
        header = f"Course: {course} | File: {file_name} | {pages}"
        if title:
            header += f" | Title: {title}"
        return f"{header}\n\n{text}"
