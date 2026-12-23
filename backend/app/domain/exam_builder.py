"""Building a mock exam (spec §5.6) as pure rules: how many questions each
part of the course gets, and which question types go where.

A "part" is a roadmap topic, or a whole file when the file has no topics
yet. Parts get questions in proportion to their slides, so a long topic is
asked about more than a short one, as in a real exam.
"""

from collections.abc import Hashable, Sequence

GRACE_SEC = 30  # an answer sent this long after the end still counts (slow networks)


def allocate[K: Hashable](weights: Sequence[tuple[K, int]], total: int) -> dict[K, int]:
    """Split total questions over the parts in proportion to their weights
    (their slides). Each part gets the whole number of its share; the
    leftover questions go to the biggest remainders, the earlier part first
    on a tie, so the counts always add up to total. A part without weight
    gets none, unless no part has any: then they all count the same.
    Integer arithmetic, so equal shares really tie."""
    if total <= 0 or not weights:
        return {key: 0 for key, _ in weights}
    sizes = [(key, max(weight, 0)) for key, weight in weights]
    if not any(size for _, size in sizes):
        sizes = [(key, 1) for key, _ in sizes]
    whole = sum(size for _, size in sizes)
    counts = {key: total * size // whole for key, size in sizes}
    remainders = [total * size % whole for _, size in sizes]
    leftover = total - sum(counts.values())
    biggest = sorted(range(len(sizes)), key=lambda i: -remainders[i])  # stable
    for i in biggest[:leftover]:
        counts[sizes[i][0]] += 1
    return counts


def deal_types[K: Hashable](
    plan: Sequence[str], counts: Sequence[tuple[K, int]]
) -> dict[K, list[str]]:
    """Give each part its question types. The plan (the exam's types, already
    spread out: mcq, true_false, mcq, multi…) is dealt like cards, one to each
    part in turn while it still needs questions, so every part gets a mix.
    The plan is as long as the counts add up to."""
    out: dict[K, list[str]] = {key: [] for key, _ in counts}
    waiting = [[key, n] for key, n in counts if n > 0]
    turn = 0
    for kind in plan:
        if not waiting:
            break
        turn %= len(waiting)
        key, n = waiting[turn]
        out[key].append(kind)
        if n == 1:
            waiting.pop(turn)  # the next part moves into this turn
        else:
            waiting[turn][1] = n - 1
            turn += 1
    return out
