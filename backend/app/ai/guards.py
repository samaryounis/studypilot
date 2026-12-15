"""Safety helpers (spec §5.3.3), each a small pure function."""

import re
from dataclasses import dataclass

_MARKER = re.compile(r"\[(S\d+)\]")
_SPACE_BEFORE_PUNCT = re.compile(r"\s+([.,;:!?؟])")


def neutralize_delimiters(text: str) -> str:
    """Stop untrusted text from 'closing' its data block early or opening a
    fake one: <<< and >>> become look-alike characters."""
    return text.replace("<<<", "‹‹‹").replace(">>>", "›››")


def wrap_untrusted(label: str, text: str) -> str:
    return f"<<<{label}\n{neutralize_delimiters(text)}\n{label}>>>"


def clamp_text(text: str, max_chars: int) -> str:
    return text if len(text) <= max_chars else text[:max_chars]


@dataclass(frozen=True)
class VerifiedAnswer:
    valid_markers: list[str]  # in order of first appearance, no duplicates
    cleaned_answer: str
    ok: bool  # at least one valid citation survived


def verify_markers(answer: str, known_labels: set[str]) -> VerifiedAnswer:
    """Keep only markers that point to sources we actually gave the model;
    remove the rest from the text. Only markers written in the answer count:
    a source listed in used_sources but never cited in the text supports
    nothing a student can see."""
    valid: list[str] = []

    def keep_or_drop(match: re.Match) -> str:
        label = match.group(1)
        if label in known_labels:
            if label not in valid:
                valid.append(label)
            return match.group(0)
        return ""

    cleaned = _MARKER.sub(keep_or_drop, answer)
    cleaned = _SPACE_BEFORE_PUNCT.sub(r"\1", re.sub(r"[ \t]{2,}", " ", cleaned)).strip()
    return VerifiedAnswer(valid_markers=valid, cleaned_answer=cleaned, ok=bool(valid))
