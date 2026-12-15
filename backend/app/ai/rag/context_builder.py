"""ContextBuilder: number the retrieved chunks [S1]..[Sn] for the LLM and keep
them within a token budget. Separate so the source format changes in one spot."""

from app.ai.guards import wrap_untrusted
from app.core.types import ScoredChunk, SourceBundle


class ContextBuilder:
    def build(self, hits: list[ScoredChunk], max_tokens: int) -> SourceBundle:
        labels: dict[str, ScoredChunk] = {}
        blocks: list[str] = []
        used = 0
        for hit in hits:
            # Always keep the best chunk, then stop before going over budget.
            if labels and used + hit.chunk.token_count > max_tokens:
                break
            label = self._label(len(labels) + 1)
            labels[label] = hit
            blocks.append(self._block(label, hit))
            used += hit.chunk.token_count
        return SourceBundle(
            labels=labels, rendered_text=wrap_untrusted("SOURCES", "\n\n".join(blocks))
        )

    @staticmethod
    def _label(i: int) -> str:
        return f"S{i}"

    @staticmethod
    def _block(label: str, hit: ScoredChunk) -> str:
        c = hit.chunk
        pages = str(c.page_start) if c.page_start == c.page_end else f"{c.page_start}-{c.page_end}"
        kind = ", speaker notes" if c.source_kind == "notes" else ""
        # A formula-only slide has no title; name it after its section instead.
        title = c.title or (f"{c.section_title} (cont.)" if c.section_title else "-")
        return (
            f"[{label}] file: {hit.file_name}, slide/page: {pages}{kind}, title: {title}\n{c.text}"
        )
