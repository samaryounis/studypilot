"""Does a chat message ask to see the slides about something? ("show me the
slides about normalization", "which slides cover quicksort?", "وريني
السلايدز اللي عن الـ normalization", "فين الـ recursion في السلايدز؟")
Cheap word checks, so the chat can answer with links to those slides, found
by search and listed by code: no AI writes the reply (spec F5).

They are strict on purpose: the request has to be the whole message, so
"explain the slides about X" or "show me the slides about X and explain them"
stay questions for the tutor, whose answer links its slides anyway. Pure:
no I/O."""

import re
from dataclasses import dataclass

MAX_CHARS = 160  # longer messages are questions, not "show me"
MAX_TOPIC_CHARS = 80


@dataclass(frozen=True)
class SlidesRequest:
    """She asked for the slides about `topic`, as she wrote it (its case and
    letter forms kept: the search looks for her words)."""

    topic: str


# English: "show me the slides about X", "which lecture covers X",
# "where is X in the slides?".
_SHOW = (
    r"(?:(?:can|could|would|will) you\s+)?(?:please\s+)?"
    r"(?:show|give|find|get|send|open|list|share|pull up|bring up|point me to|take me to)"
    r"(?:\s+me)?"
)
_SLIDES = r"(?:(?:the|all(?:\s+the)?|some|any|my|our)\s+)?(?:slides?|lectures?|pages?)"
_COVERS = (
    r"(?:talks?\s+about|(?:is|are)\s+(?:about|on)|covers?|explains?|mentions?|discuss(?:es)?"
    r"|ha(?:s|ve)|shows?|deals?\s+with|goes\s+(?:over|into)|go\s+(?:over|into))"
)
_ABOUT = (
    r"(?:about|on|for|regarding|covering|explaining|mentioning|discussing|with"
    rf"|(?:that|which)\s+{_COVERS})"
)
_IN_SLIDES = r"in\s+(?:(?:the|my|our)\s+)?(?:slides|lectures?)"

# Egyptian Arabic: "وريني / طلعلي / هاتلي ... السلايدز اللي عن X", "فين X في
# السلايدز", "انهي سلايد بتتكلم عن X". Letter variants (ى/ي, ة/ه, أ/ا) are
# in the patterns, so the topic keeps the letters she typed.
_AR_SHOW = (
    r"(?:ت?ور[يى]ن[يى]|ورينا|ت?طلع(?:ي)?ل[يى]|هات(?:ي)?ل[يى]|ت?جي?ب(?:ي)?ل[يى]"
    r"|ت?[اأ]?عرض(?:ي)?ل[يى]|ت?[اأ]?فتح(?:ي)?ل[يى]|ت?[اأ]?بعت(?:ي)?ل[يى]|ت?شوف(?:ي)?ل[يى]"
    r"|(?:عايز|عاوز)[هة]?\s+[اأ]شوف|[اأ]شوف)"
)
_AR_SLIDES = r"(?:كل\s+)?(?:ال\s?)?(?:سلايد(?:ز|ات)?|slides?|شرا[ئي]ح|محاضر(?:[هة]|ات))"
_AR_ABOUT = (
    r"(?:الل[يى]\s+)?(?:بتتكلم|بيتكلم|متكلم[هة]?|بتشرح|بيشرح|شارح[هة]?|فيها|فيه|فيهم"
    r"|بتاع(?:[هة]|ت)?|عن)(?:\s+عن)?"
)

_PATTERNS = tuple(
    re.compile(p, re.IGNORECASE)
    for p in (
        rf"{_SHOW}\s+{_SLIDES}\s+{_ABOUT}\s+(?P<topic>.+)",
        rf"{_SHOW}\s+where\s+(?P<topic>.+?)\s+(?:is|are)\s+{_IN_SLIDES}",
        rf"(?:which|what)\s+(?:slides?|lectures?|pages?)\s+{_COVERS}\s+(?P<topic>.+)",
        rf"where\s+(?:are|is|can i find|do i find|should i look for)\s+{_SLIDES}\s+{_ABOUT}"
        rf"\s+(?P<topic>.+)",
        rf"where\s+(?:is|are|can i find|do i find)\s+(?P<topic>.+?)\s+{_IN_SLIDES}",
        rf"{_SLIDES}\s+(?:about|on|for|covering|regarding)\s+(?P<topic>.+)",
        rf"{_AR_SHOW}\s+{_AR_SLIDES}(?:\s+{_AR_ABOUT})?\s+(?P<topic>.+)",
        rf"فين\s+{_AR_SLIDES}(?:\s+{_AR_ABOUT})?\s+(?P<topic>.+)",
        rf"فين\s+(?P<topic>.+?)\s+(?:في|ف)\s+{_AR_SLIDES}",
        rf"(?:[اأ]نهي|[اأ]ني|[اإ]يه|[اأ]ي)\s+{_AR_SLIDES}\s+{_AR_ABOUT}\s+(?P<topic>.+)",
        rf"{_AR_SLIDES}\s+{_AR_ABOUT}\s+(?P<topic>.+)",
    )
)

_LEAD = re.compile(r"^(?:(?:please|pls|plz|hey|hi|ok|okay|so|لو سمحتي?|ممكن|بليز)[\s,،]+)+", re.I)
_TAIL = re.compile(
    r"(?:[\s?!.؟،,]+|\s+(?:please|pls|plz|now|thanks|thank you|لو سمحتي?|بليز|دلوقتي|دلوقت"
    r"|بسرع[هة]))+$",
    re.IGNORECASE,
)
_QUOTES = "\"'“”«»‘’` -:"
# Words before the topic itself: "the", "اللي", "شرح الـ ..."; and the Arabic
# article on an English term ("الـ normalization" -> "normalization").
_TOPIC_LEAD = re.compile(
    r"^(?:the|a|an|topic of|part about|section on|subject of|اللي|موضوع|جزء|حت[هة]|شرح)\s+", re.I
)
_AL_LATIN = re.compile(r"^ال\s?(?=[A-Za-z0-9])")
# A request that goes on ("... and explain them", "... واشرحهالي") is for the tutor.
_MORE = re.compile(
    r"(?:\b(?:and|then|also)\b|&|[,،]|\sو\s?|\sثم\s|وبعدين)\s*"
    r"(?:explain|summar|tell|quiz|teach|make|test|ask|اشرح|لخص|قول|فهم|اعمل|اسال|اسأل|اختبر"
    r"|كويز|ذاكر)",
    re.IGNORECASE,
)
# Not a topic to search for: "it", "lecture 3", "tomorrow's lecture".
_NOT_TOPICS = frozenset(
    "it this that them these those again all everything".split()
    + "ده دي دى دا دول ديه تاني كلها كلهم كله".split()
)
_NUMBERED = re.compile(
    r"^(?:(?:lecture|lec|chapter|ch|week|part|section|slide|page)s?|(?:ال)?(?:محاضر[هة]|فصل"
    r"|شابتر|سلايد|جزء))\s*(?:no\.?|number|رقم)?\s*\d+$|^\d+(?:\s*-\s*\d+)?$",
    re.IGNORECASE,
)
_WHEN = re.compile(
    r"\b(?:today|tomorrow|yesterday|tonight|when|امت[يى]|بكر[هة]|النهارد[هة]|امبارح)\b", re.I
)
# A question about the slides, not a topic: "المحاضرة فيها كام سلايد؟".
_QUESTION = re.compile(r"^(?:كام|how (?:many|much))\b|^(?:ايه|إيه|اي|what)$", re.IGNORECASE)


def slides_request(message: str) -> SlidesRequest | None:
    """A request to see the slides about a topic, with the topic; None for
    anything else."""
    text = _clean(message)
    if not text or len(text) > MAX_CHARS:
        return None
    text = _TAIL.sub("", _LEAD.sub("", text))
    for pattern in _PATTERNS:
        found = pattern.fullmatch(text)
        if found:
            topic = _topic(found.group("topic"))
            return SlidesRequest(topic) if _is_topic(topic) else None
    return None


def _clean(text: str) -> str:
    """No tatweel or Arabic short vowels, one kind of apostrophe, single
    spaces. Letters keep their case and forms."""
    text = text.replace("ـ", "").replace("’", "'")
    text = re.sub("[\u064b-\u0652]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _topic(raw: str) -> str:
    text = raw.strip(_QUOTES)
    for _ in range(3):  # "شرح الـ quicksort" -> "quicksort"
        text = _AL_LATIN.sub("", _TOPIC_LEAD.sub("", text)).strip(_QUOTES)
    return text


def _is_topic(topic: str) -> bool:
    return (
        0 < len(topic) <= MAX_TOPIC_CHARS
        and topic.lower() not in _NOT_TOPICS
        and not _NUMBERED.match(topic)
        and not _WHEN.search(topic)
        and not _QUESTION.search(topic)
        and not _MORE.search(topic)
    )
