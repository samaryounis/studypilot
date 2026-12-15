import pytest

from app.ai.rag.fusion import reciprocal_rank_fusion


def test_item_found_by_both_searches_wins():
    vector = ["a", "b", "c"]
    keyword = ["c", "d"]
    fused = reciprocal_rank_fusion([vector, keyword])
    # c: 1/63 + 1/61 beats a: 1/61 alone
    assert fused[0][0] == "c"
    assert [item for item, _ in fused] == ["c", "a", "b", "d"]


def test_scores_follow_the_formula():
    fused = dict(reciprocal_rank_fusion([["x", "y"], ["y"]], k=60))
    assert fused["x"] == pytest.approx(1 / 61)
    assert fused["y"] == pytest.approx(1 / 62 + 1 / 61)


def test_ties_keep_first_seen_order():
    fused = reciprocal_rank_fusion([["a"], ["b"]])
    assert [item for item, _ in fused] == ["a", "b"]


def test_duplicates_in_one_list_vote_once():
    fused = dict(reciprocal_rank_fusion([["a", "a", "b"]]))
    assert fused["a"] == pytest.approx(1 / 61)
    assert fused["b"] == pytest.approx(1 / 63)


def test_empty_input():
    assert reciprocal_rank_fusion([]) == []
    assert reciprocal_rank_fusion([[], []]) == []
