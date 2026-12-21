"""Scoring rules (spec §5.6). Plain code, no AI and no I/O: the LLM only
gives a verdict; the numbers are always decided here."""

import re

VERDICTS = ("correct", "partially_correct", "wrong")

_BLANK_PHRASES = {
    "", "idk", "i dont know", "i don't know", "i do not know", "no idea", "dont know",
    "don't know", "not sure", "pass", "skip", "?", "-",
    "مش عارف", "مش عارفة", "لا أعرف", "لا اعرف", "معرفش", "مش فاكر", "مش فاكرة",
}  # fmt: skip
_PUNCT = re.compile(r"[^\w\s']", re.UNICODE)


def is_blank_answer(text: str | None) -> bool:
    """Empty text or an "I don't know": scored 0 without calling the LLM."""
    if text is None:
        return True
    normalized = " ".join(_PUNCT.sub(" ", text.lower().replace("’", "'")).split())
    return normalized in _BLANK_PHRASES


def score_choice(selected_index: int | None, correct_index: int) -> tuple[str, float]:
    """Multiple choice / true-false: compared by code, 1.0 or 0."""
    if selected_index is not None and selected_index == correct_index:
        return "correct", 1.0
    return "wrong", 0.0


def score_multi(selected: list[int] | None, correct: list[int]) -> tuple[str, float]:
    """Multiple answers ("select all that apply"), compared by code.
    Each right pick earns a share, each wrong pick takes one back, never below
    0: picking every option cannot beat knowing the answer. All right and
    nothing extra = 1.0."""
    picked, right = set(selected or []), set(correct)
    if picked == right:
        return "correct", 1.0
    score = max(0.0, (len(picked & right) - len(picked - right)) / len(right))
    if score == 0:
        return "wrong", 0.0
    return "partially_correct", round(score, 2)


def verdict_to_score(verdict: str, score_hint: float | None = None) -> float:
    """correct = 1.0; partially correct = hint clamped to 0.25-0.75 (default
    0.5); wrong = 0. Keeps the LLM from setting arbitrary numbers."""
    if verdict == "correct":
        return 1.0
    if verdict == "partially_correct":
        if score_hint is None:
            return 0.5
        return min(0.75, max(0.25, score_hint))
    if verdict == "wrong":
        return 0.0
    raise ValueError(f"Unknown verdict: {verdict!r}")


def quiz_score(scores: list[float]) -> float:
    """Average; an empty quiz scores 0."""
    return round(sum(scores) / len(scores), 4) if scores else 0.0
