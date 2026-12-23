from app.domain.exam_builder import allocate, deal_types


def test_questions_follow_the_slides():
    assert allocate([("a", 10), ("b", 30)], 8) == {"a": 2, "b": 6}
    # Leftovers go to the biggest remainders: 10*2/3 = 6.67, 10*1/3 = 3.33.
    assert allocate([("a", 20), ("b", 10)], 10) == {"a": 7, "b": 3}


def test_counts_always_add_up():
    for total in range(0, 25):
        counts = allocate([("a", 7), ("b", 3), ("c", 11), ("d", 1)], total)
        assert sum(counts.values()) == total


def test_ties_go_to_the_earlier_part():
    assert allocate([("a", 1), ("b", 1), ("c", 1)], 4) == {"a": 2, "b": 1, "c": 1}
    assert allocate([("a", 1), ("b", 1), ("c", 1)], 2) == {"a": 1, "b": 1, "c": 0}


def test_parts_without_slides():
    assert allocate([("a", 0), ("b", 5)], 3) == {"a": 0, "b": 3}
    assert allocate([("a", 0), ("b", 0)], 3) == {"a": 2, "b": 1}  # none has any: equal
    assert allocate([], 5) == {}
    assert allocate([("a", 4)], 0) == {"a": 0}


def test_every_part_gets_a_mix_of_types():
    plan = ["mcq", "true_false", "mcq", "multi", "mcq", "true_false"]
    dealt = deal_types(plan, [("a", 3), ("b", 2), ("c", 1)])
    assert dealt == {
        "a": ["mcq", "multi", "true_false"],
        "b": ["true_false", "mcq"],
        "c": ["mcq"],
    }
    assert sorted(t for types in dealt.values() for t in types) == sorted(plan)


def test_dealing_skips_empty_parts():
    assert deal_types(["mcq", "mcq"], [("a", 0), ("b", 2)]) == {"a": [], "b": ["mcq", "mcq"]}
