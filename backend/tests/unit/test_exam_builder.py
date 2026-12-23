from app.domain.exam_builder import allocate, deal_types, paper_minutes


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


def test_an_exam_like_a_paper_gets_the_papers_time_for_its_share():
    # Only choice questions on the paper: by count. 30 of 40 in 2 hours: 90.
    assert paper_minutes(120, None, [None] * 30, 40, 0) == 90
    # Written questions too, marks printed: by marks. 12 of 40 marks: 36 -> 40.
    assert paper_minutes(120, 40, [2.0] * 6, 7, 1) == 40
    # Written questions of unknown weight, or no time printed: 1.5 a question.
    assert paper_minutes(120, None, [None] * 6, 6, 1) == 10
    assert paper_minutes(None, None, [None] * 30, 30, 0) == 45
    # Within the exam limits.
    assert paper_minutes(240, None, [None] * 50, 50, 0) == 180
    assert paper_minutes(60, None, [None] * 2, 40, 0) == 10
