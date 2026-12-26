from app.domain.slide_ranges import FoundSlides, reading_order


def hit(file, order, start, end, rank):
    return FoundSlides(file, order, start, end, rank, item=f"{file}{start}")


def pages(runs):
    return [(r.file, r.page_start, r.page_end) for r in runs]


def test_neighbouring_and_overlapping_slides_join_into_one_link():
    found = [
        hit("L4", 0, 30, 30, 2),
        hit("L4", 0, 27, 27, 1),
        hit("L4", 0, 28, 29, 0),  # 27, 28-29, 30: one run
        hit("NF", 1, 1, 4, 3),
        hit("NF", 1, 3, 3, 4),  # inside 1-4
        hit("L4", 0, 33, 33, 5),  # 31-32 missing: a run of its own
    ]
    runs, more = reading_order(found, limit=8)
    assert pages(runs) == [("L4", 27, 30), ("L4", 33, 33), ("NF", 1, 4)]
    assert more == 0
    first = runs[0]
    assert first.rank == 0 and first.items == ("L427", "L428", "L430")  # page order


def test_files_come_in_course_order_whatever_matched_best():
    found = [hit("Lecture 5", 4, 10, 12, 0), hit("Lecture 2", 1, 3, 3, 1)]
    runs, _ = reading_order(found, limit=8)
    assert pages(runs) == [("Lecture 2", 3, 3), ("Lecture 5", 10, 12)]


def test_only_the_best_runs_are_kept_and_the_rest_counted():
    found = [hit("L", 0, page, page, rank) for rank, page in enumerate([20, 2, 14, 8, 26])]
    runs, more = reading_order(found, limit=3)
    assert pages(runs) == [("L", 2, 2), ("L", 14, 14), ("L", 20, 20)]  # ranks 1, 2, 0
    assert more == 2


def test_nothing_found_lists_nothing():
    assert reading_order([], limit=8) == ([], 0)
