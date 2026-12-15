import math

from app.ai.embeddings import HashingEmbedder
from app.ai.rag.retriever import keyword_terms


def _cos(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


async def test_vectors_are_unit_length_768_and_deterministic():
    e = HashingEmbedder()
    [v1, v2] = await e.embed_documents(["third normal form", "third normal form"])
    assert len(v1) == 768
    assert math.isclose(math.sqrt(sum(x * x for x in v1)), 1.0)
    assert v1 == v2


async def test_shared_words_mean_higher_similarity():
    e = HashingEmbedder()
    q = await e.embed_query("normal form")
    near, far = await e.embed_documents(["third normal form rules", "sql join syntax"])
    assert _cos(q, near) > _cos(q, far)


async def test_empty_text_still_gives_a_unit_vector():
    [v] = await HashingEmbedder().embed_documents([""])
    assert math.isclose(sum(x * x for x in v), 1.0)


def test_keyword_terms_drop_stopwords_and_duplicates():
    assert keyword_terms("What is the Third normal form? third!") == ["third", "normal", "form"]
    assert keyword_terms("ما هو التطبيع في قواعد البيانات") == ["التطبيع", "قواعد", "البيانات"]
