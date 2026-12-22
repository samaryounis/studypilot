"""Does a chat message look like it is about the student's planner ("remind
me...", "add a quiz on Thursday", "what's due?")? A cheap word check, so only
those messages pay for the AI call that reads them properly; everything else
goes straight to the tutor. Pure: no I/O."""

import re

# Words that begin a planner request (Egyptian Arabic and English). A word
# matches when it starts with one of these, so "ضيفيلي" and "reminders" count.
_STARTS = (
    # Arabic: remind, add, put, write down, task, appointment, deadline, due...
    "فكرن",
    "فكرين",
    "ذكرن",
    "ذكرين",
    "نبهن",
    "نبهين",
    "ضيف",
    "اضيف",
    "أضيف",
    "اضف",
    "أضف",
    "سجل",
    "حطل",
    "حطي",
    "مهمة",
    "مهمه",
    "مهام",
    "تاسك",
    "ميعاد",
    "مواعيد",
    "موعد",
    "ديدلاين",
    "تسليم",
    "عليا",
    "ورايا",
    # English
    "remind",
    "schedule",
    "task",
    "todo",
    "to-do",
    "deadline",
    "due",
    "upcoming",
)
_PHRASES = ("what do i have", "add a", "add an", "add my", "add quiz", "add exam")
_WORD = re.compile(r"[\w'’-]+", re.UNICODE)
_WHATS_DUE = {"what's due?", "whats due?", "what's due", "whats due", "what’s due?"}


def _normalize(text: str) -> str:
    # Arabic: one form of alef, no tatweel, so spelling variants match.
    text = text.lower().replace("ـ", "")
    return re.sub("[إأآ]", "ا", text)


def is_whats_due(text: str) -> bool:
    """The "What's due?" button's exact message: answered with no AI call."""
    return text.strip().lower() in _WHATS_DUE


def looks_like_planner(text: str) -> bool:
    norm = _normalize(text)
    if any(p in norm for p in _PHRASES):
        return True
    starts = tuple(_normalize(s) for s in _STARTS)
    return any(word.startswith(starts) for word in _WORD.findall(norm))
