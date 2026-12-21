from app.domain.roadmap import (
    OutlinePage,
    TopicPlan,
    content_pages,
    estimate,
    repair,
    single_topic,
    topic_range,
)


def page(n, title="Slide", quizzable=True, end=None):
    return OutlinePage(page=n, title=title, first_line="x", quizzable=quizzable, page_end=end)


def plan(name, lo, hi, prereqs=(), minutes=0):
    return TopicPlan(name, "", lo, hi, list(prereqs), minutes)


OUTLINE = [page(1, "Lecture 4"), *[page(n, f"Topic {n}") for n in range(2, 13)], page(13, "Thanks")]


def ranges(topics):
    return [(t.page_from, t.page_to) for t in topics]


def test_title_and_thank_you_slides_are_not_content():
    assert [p.page for p in content_pages(OUTLINE)] == list(range(2, 13))


def test_topic_count_grows_with_the_file():
    assert topic_range(23) == (3, 4, 8)
    assert topic_range(30) == (4, 5, 10)
    assert topic_range(6) == (1, 1, 2)
    assert topic_range(600) == (25, 25, 25)


def test_an_untitled_slide_with_text_is_content():
    outline = [page(1, None), page(2, "Agenda"), page(3, None, quizzable=False)]
    assert [p.page for p in content_pages(outline)] == [1]


def test_good_topics_are_kept_in_page_order():
    out = repair([plan("B", 7, 12), plan("A", 2, 6)], OUTLINE)
    assert [t.name for t in out] == ["A", "B"]
    assert ranges(out) == [(2, 6), (7, 12)]


def test_overlaps_are_cut_and_forgotten_slides_join_the_topic_before():
    out = repair([plan("A", 2, 6), plan("B", 5, 8), plan("C", 11, 12)], OUTLINE)
    assert ranges(out) == [(2, 6), (7, 10), (11, 12)]


def test_slides_forgotten_before_the_first_topic_join_it():
    assert ranges(repair([plan("A", 5, 12)], OUTLINE)) == [(2, 12)]


def test_ranges_outside_the_file_are_clamped_and_empty_topics_dropped():
    plans = [plan("A", -3, 6), plan("", 7, 8), plan("B", 7, 99), plan("Agenda", 1, 1)]
    out = repair(plans, OUTLINE)
    assert [t.name for t in out] == ["A", "B"]
    assert ranges(out) == [(1, 6), (7, 13)]


def test_prerequisites_point_only_to_earlier_kept_topics():
    out = repair([plan("B", 7, 12, prereqs=[1, 2, 5]), plan("A", 2, 6, prereqs=[0])], OUTLINE)
    assert [t.prereqs for t in out] == [[], [0]]


def test_ranges_snap_to_slides_kept_together():
    outline = [page(1, "Sorting", end=3), page(4, "Merge", end=7), page(8, "Heap"), page(9, "Heap")]
    out = repair([plan("A", 2, 5), plan("B", 6, 9)], outline)
    assert ranges(out) == [(1, 7), (8, 9)]  # never ends inside slides 4-7


def test_nothing_usable_gives_nothing():
    assert repair([plan("A", 50, 60)], OUTLINE) == []


def test_a_small_file_is_one_topic_named_after_its_first_real_title():
    topic = single_topic([page(1, "Outline"), page(2, "Hash Tables"), page(3, "Probing")], "L.pdf")
    assert (topic.name, topic.page_from, topic.page_to) == ("Hash Tables", 2, 3)


def test_estimates_fall_back_to_two_minutes_a_slide():
    assert estimate(5, 12) == 12
    assert estimate(5, 0) == 10
    assert estimate(5, 500) == 10
