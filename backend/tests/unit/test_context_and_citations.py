from app.ai.rag.citations import CitationBuilder
from app.ai.rag.context_builder import ContextBuilder
from tests.fakes.chunks import hit


def test_sources_are_numbered_with_file_page_and_title():
    hits = [
        hit("3NF text", page=12, title="Third Normal Form", file_name="L3.pdf"),
        hit("notes text", page=12, page_end=13, source_kind="notes"),
    ]
    bundle = ContextBuilder().build(hits, max_tokens=1000)
    assert list(bundle.labels) == ["S1", "S2"]
    assert "[S1] file: L3.pdf, slide/page: 12, title: Third Normal Form\n3NF text" in (
        bundle.rendered_text
    )
    assert "slide/page: 12-13, speaker notes" in bundle.rendered_text
    assert bundle.rendered_text.startswith("<<<SOURCES") and bundle.rendered_text.endswith(
        "SOURCES>>>"
    )


def test_budget_keeps_best_chunk_and_stops_before_overflow():
    hits = [hit("a", token_count=500), hit("b", token_count=400), hit("c", token_count=50)]
    bundle = ContextBuilder().build(hits, max_tokens=600)
    assert list(bundle.labels) == ["S1"]
    big = ContextBuilder().build([hit("x", token_count=5000)], max_tokens=100)
    assert list(big.labels) == ["S1"]  # never empty


def test_citations_from_markers():
    h = hit("word " * 100, page=4, file_name="L1.pptx")
    bundle = ContextBuilder().build([h], max_tokens=1000)
    [citation] = CitationBuilder().from_markers(["S1"], bundle)
    assert (citation.file_name, citation.page_start, citation.marker) == ("L1.pptx", 4, "S1")
    assert len(citation.snippet) == 200 and citation.snippet.endswith("…")
    assert citation.viewer_url == f"/materials/{h.chunk.material_id}?page=4"
