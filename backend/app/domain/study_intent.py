"""Does a chat message ask to start studying ("where do I start?", "ابدأ
منين؟", "I'm studying Sorting now, where do I start?") or say that the
section she is reading is done ("I finished", "خلصت")? Cheap word checks, so
ordinary questions go straight to the tutor.

They are strict on purpose: the request has to end the message, so "where do
I start the recursion?" stays a question for the tutor. Pure: no I/O."""

import re
from dataclasses import dataclass

MAX_CHARS = 160  # longer messages are questions, not "let's study"

_END = r"\s*(?:now|today|tonight|first|please|دلوقتي|دلوقت|النهارده|الاول)?\s*[?!.؟]*\s*$"
_HINT = r"(?P<hint>[^?!.؟،,]+?)"

# "Where do I start?": may name a topic after "with", "from" or "in".
_QUESTIONS = (
    r"where (?:do|should|can|shall) i (?:start|begin)",
    r"where to (?:start|begin)",
    r"what (?:should|do|shall) i study(?: first)?",
    r"ابدا منين",
    r"نبدا منين",
    r"ابدا من فين",
    r"اذاكر (?:ايه|اي)(?: الاول)?",
    r"نذاكر (?:ايه|اي)(?: الاول)?",
)
# "Help me study": may name a topic right after.
_VERBS = (
    r"help me (?:study|revise)",
    r"study with me",
    r"(?:let'?s|lets) study",
    r"start studying",
    r"i want to study",
    r"ذاكر معايا",
    r"ذاكري معايا",
    r"يلا نذاكر",
    r"عايزه? اذاكر",
    r"ابدا اذاكر",
    r"ابدا مذاكره",
)
_QUESTION = re.compile(
    rf"(?:{'|'.join(_QUESTIONS)})(?:\s+(?:with|from|in|on|ب|في|من)\s*{_HINT})?{_END}"
)
_VERB = re.compile(rf"(?:{'|'.join(_VERBS)})(?:\s+{_HINT})?{_END}")
# "I'm studying Sorting now, ..." names the topic before the question.
_STUDYING = re.compile(
    r"(?:(?:i'?m|i am) (?:studying|revising)|بذاكر|هذاكر|بنذاكر)\s+(?P<hint>[^?!.؟،,]+)"
)
_FILLER = re.compile(
    r"^(?:the|about|for|ال|في|عن)\s+|\s+(?:now|today|tonight|first|دلوقتي|دلوقت|النهارده|الاول)$"
)

_FINISHED = (
    re.compile(
        r"^(?:ok(?:ay)?\s+|yes\s+|yeah\s+)?(?:i\s+|i'?m\s+|i am\s+)?(?:finished|done)"
        r"(?:\s+(?:with\s+)?(?:it|this|this section|the section|this part|reading|the slides))?$"
    ),
    re.compile(
        r"^(?:خلاص\s+)?خلصت(?:ها|ه|و)?"
        r"(?:\s+(?:السكشن|الجزء|القرايه|القراءه|السلايدز|السلايد|المذاكره|ده|دي))?$"
    ),
)


@dataclass(frozen=True)
class StudyRequest:
    """She asked to study; `hint` is the topic she named, if any."""

    hint: str | None = None


def normalize(text: str) -> str:
    """Lower case, one form of each Arabic letter, no tatweel or accents, and
    one kind of apostrophe, so spelling variants match."""
    text = text.lower().replace("ـ", "").replace("’", "'")
    text = re.sub("[إأآ]", "ا", text).replace("ى", "ي").replace("ة", "ه")
    text = re.sub("[\u064b-\u0652]", "", text)  # Arabic short vowels
    return re.sub(r"\s+", " ", text).strip()


def study_request(message: str) -> StudyRequest | None:
    """A request to start studying, with the topic she named; None for
    anything else."""
    text = normalize(message)
    if not text or len(text) > MAX_CHARS:
        return None
    found = _QUESTION.search(text) or _VERB.search(text)
    if found is None:
        return None
    hint = found.group("hint")
    if not hint:
        before = _STUDYING.search(text[: found.start()])
        hint = before.group("hint") if before else None
    return StudyRequest(hint=_clean(hint) if hint else None)


def finished_section(message: str) -> bool:
    """Whether she says the section she is reading is done: "I finished",
    "done with this section", "خلصت"."""
    text = re.sub(r"[?!.؟،,]+", " ", normalize(message)).strip()
    return any(p.match(text) for p in _FINISHED)


def _clean(hint: str) -> str | None:
    text = hint.strip(" -:")
    for _ in range(3):  # "the trees now" -> "trees"
        text = _FILLER.sub("", text).strip()
    return text or None
