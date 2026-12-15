"""CitationBuilder: verified markers -> citation objects (file, page, snippet,
viewer link). Shared later by chat, quizzes and exams."""

from uuid import UUID

from app.core.types import Citation, SourceBundle

SNIPPET_CHARS = 200


class CitationBuilder:
    def from_markers(self, markers: list[str], bundle: SourceBundle) -> list[Citation]:
        citations = []
        for marker in markers:
            hit = bundle.labels[marker]
            c = hit.chunk
            citations.append(
                Citation(
                    marker=marker,
                    material_id=c.material_id,
                    file_name=hit.file_name,
                    page_start=c.page_start,
                    page_end=c.page_end,
                    snippet=self._snippet(c.text),
                    viewer_url=self._viewer_url(c.material_id, c.page_start),
                )
            )
        return citations

    def for_chunk(self, chunk, file_name: str, marker: str = "S1") -> Citation:
        """A citation for one known chunk (e.g. a quiz question's source slide)."""
        return Citation(
            marker=marker,
            material_id=chunk.material_id,
            file_name=file_name,
            page_start=chunk.page_start,
            page_end=chunk.page_end,
            snippet=self._snippet(chunk.text),
            viewer_url=self._viewer_url(chunk.material_id, chunk.page_start),
        )

    @staticmethod
    def _snippet(text: str, n: int = SNIPPET_CHARS) -> str:
        flat = " ".join(text.split())
        return flat if len(flat) <= n else flat[: n - 1].rstrip() + "…"

    @staticmethod
    def _viewer_url(material_id: UUID, page: int) -> str:
        return f"/materials/{material_id}?page={page}"
