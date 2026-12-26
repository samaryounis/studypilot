"""How the chat lists the slides it found for "show me the slides about X":
neighbouring slides of one file become one link ("slides 27–30"), the best
links are kept, and they come in the order of the course (its files in
order, then the slides in order), so the list reads like the lectures.
Pure: no I/O."""

from collections.abc import Hashable, Sequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class FoundSlides:
    """One search hit: some pages of one file, and how good a match it was."""

    file: Hashable
    file_order: int  # the file's place in the course
    page_start: int
    page_end: int
    rank: int  # 0: the best match
    item: Any = None  # the caller's own data for it


@dataclass(frozen=True)
class SlideRun:
    """Neighbouring slides of one file, listed as one link."""

    file: Hashable
    file_order: int
    page_start: int
    page_end: int
    rank: int  # its best hit's
    items: tuple[Any, ...]  # its hits' own data, in page order


def reading_order(found: Sequence[FoundSlides], limit: int) -> tuple[list[SlideRun], int]:
    """The `limit` best runs of slides in the order of the course, and how
    many more there were. Slides next to each other (or overlapping) join
    into one run."""
    by_file: dict[Hashable, list[FoundSlides]] = {}
    for hit in found:
        by_file.setdefault(hit.file, []).append(hit)
    runs: list[SlideRun] = []
    for hits in by_file.values():
        hits.sort(key=lambda h: (h.page_start, h.page_end))
        group = [hits[0]]
        for hit in hits[1:]:
            if hit.page_start <= max(h.page_end for h in group) + 1:
                group.append(hit)
            else:
                runs.append(_run(group))
                group = [hit]
        runs.append(_run(group))
    best = sorted(runs, key=lambda r: r.rank)[:limit]
    return sorted(best, key=lambda r: (r.file_order, r.page_start)), len(runs) - len(best)


def _run(group: list[FoundSlides]) -> SlideRun:
    first = group[0]
    return SlideRun(
        file=first.file,
        file_order=first.file_order,
        page_start=first.page_start,
        page_end=max(h.page_end for h in group),
        rank=min(h.rank for h in group),
        items=tuple(h.item for h in group),
    )
