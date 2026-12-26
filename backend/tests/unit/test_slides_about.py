"""Which search hits "show me the slides about X" lists. The similarities are
the ones real Gemini embeddings gave on a real algorithms lecture."""

from types import SimpleNamespace

from app.ai.rag.retriever import slides_about
from app.core.types import RetrievalResult, ScoredChunk

FLOOR = 0.65


def hit(page, text, vector=None, keyword=None, title=None):
    chunk = SimpleNamespace(page_start=page, page_end=page, text=text, title=title)
    return ScoredChunk(chunk, "Lecture_4.pdf", vector_score=vector, keyword_rank=keyword)


def found(*hits):
    scores = [h.vector_score for h in hits if h.vector_score is not None]
    keyword = sum(h.keyword_rank is not None for h in hits)
    return RetrievalResult(list(hits), max(scores, default=0.0), keyword)


def pages(matches):
    return [h.chunk.page_start for h in matches.hits]


def test_the_slides_with_every_word_come_first_best_keyword_match_first():
    result = found(
        hit(25, "Master theorem examples T(n) = 9T(n/3)+n", 0.776, keyword=2),
        hit(23, "Changing variable, then the master theorem", 0.783, keyword=1),
        hit(10, "Solving recurrences: the substitution method", 0.722),
        hit(1, "This lecture: the master method", 0.705, keyword=3),  # "theorem" missing
    )
    matches = slides_about(result, "the Master Theorem", FLOOR)
    assert matches.by_words
    assert pages(matches) == [23, 25]  # not the close-in-meaning substitution slide


def test_a_title_counts_as_the_slides_words():
    result = found(hit(30, "T(n) = T(n-1) + n", 0.69, keyword=1, title="Quicksort Analysis"))
    assert pages(slides_about(result, "quicksort", FLOOR)) == [30]


def test_without_the_words_the_slides_closest_in_meaning():
    # "quiksort" (a typo): no slide has the word, five are clearly closest.
    result = found(
        hit(27, "Quicksort by Hoare (1962)", 0.729),
        hit(28, "Quicksort Algorithm", 0.727),
        hit(30, "Quicksort Analysis", 0.685),
        hit(31, "Best-Case Complexity", 0.679),
        hit(32, "Worst-Case and Average-Case Complexity", 0.659),
        hit(4, "Recurrences: merge sort", 0.625),
        hit(18, "Solving Recurrences", 0.605),
    )
    matches = slides_about(result, "quiksort", FLOOR)
    assert not matches.by_words
    assert pages(matches) == [27, 28, 30, 31, 32]


def test_meaning_alone_must_be_close_to_the_best_match():
    result = found(
        hit(3, "Second normal form", 0.76),
        hit(1, "Third normal form", 0.70),
        hit(18, "Solving Recurrences", 0.67),  # above the floor, but 0.09 below the best
    )
    assert pages(slides_about(result, "2NF", FLOOR)) == [3, 1]


def test_a_topic_the_slides_dont_cover_finds_nothing():
    # "dynamic programming" in a lecture on recurrences and sorting.
    result = found(
        hit(15, "Solving Recurrences", 0.640),
        hit(14, "Solving Recurrences", 0.639),
        hit(1, "This lecture: programming the sorts", 0.62, keyword=1),  # one word only
    )
    matches = slides_about(result, "dynamic programming", FLOOR)
    assert matches.hits == [] and not matches.by_words


def test_no_hits_at_all():
    assert slides_about(found(), "anything", FLOOR).hits == []
