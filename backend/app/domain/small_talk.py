"""Greetings and thanks, answered at once by code: no slide search and no AI
call, which took several seconds for a plain "hi". Only a message made of
nothing but these phrases counts; anything else goes the normal way (where
the AI still recognizes other small talk, just more slowly)."""

import re

_TASHKEEL = re.compile(r"[\u064B-\u0652\u0640]")  # short vowels and tatweel
_NOT_WORD = re.compile(r"[^\w\s]", re.UNICODE)  # punctuation and emoji
_STRETCHED = re.compile(r"(\w)\1{2,}")  # "hiii", "هلااا"

# Phrases per kind, after normalizing (no hamza on alef, ه for ة, ي for ى).
_PHRASES: dict[str, list[str]] = {
    "salam": ["السلام عليكم", "سلام عليكم", "سلام", "السلام عليكم ورحمه الله", "salam",
              "salam alaikum", "assalamu alaikum", "as salamu alaikum"],
    "thanks": ["شكرا", "شكرا جزيلا", "شكرا ليك", "شكرا ليكي", "متشكر", "متشكره", "تسلم",
               "تسلمي", "تسلم ايدك", "ميرسي", "thanks", "thank you", "thank you so much", "thx",
               "ty", "merci"],
    "bye": ["باي", "مع السلامه", "bye", "goodbye", "bye bye", "see you"],
    "morning": ["صباح الخير", "صباح النور", "good morning"],
    "evening": ["مساء الخير", "مساء النور", "good evening"],
    "how": ["ازيك", "عامل ايه", "عامله ايه", "اخبارك ايه", "اخبارك", "ايه الاخبار", "how are you",
            "how r u", "whats up", "what's up", "sup"],
    "hello": ["هلا", "هلا والله", "اهلا", "اهلا وسهلا", "اهلين", "مرحبا", "مرحبتين", "هاي",
              "hi", "hello", "hey", "hey there", "hi there", "hiya", "yo"],
}  # fmt: skip
# Longest first, so "شكرا جزيلا" is taken whole before "شكرا".
_ALL = sorted(((p, k) for k, ps in _PHRASES.items() for p in ps), key=lambda x: -len(x[0]))
_PATTERN = re.compile(
    r"(?<!\w)(" + "|".join(re.escape(p) for p, _ in _ALL) + r")(?!\w)", re.UNICODE
)
_KIND = dict(_ALL)
_FILLER = {"يا", "و", "ya", "and", "bot", "بوت", "studypilot"}  # "hi bot", "و شكرا"

_REPLIES = {
    # Worded so they fit anyone, whoever is asking.
    "ar": {
        "salam": "وعليكم السلام! 👋 أنا جاهز لأي سؤال عن سلايداتك، وكمان فيه كويزات في تبويب Quiz.",
        "thanks": "العفو! 😊 لو فيه سؤال تاني عن السلايدات أنا موجود.",
        "bye": "مع السلامة! بالتوفيق في المذاكرة 📚",
        "morning": "صباح النور! ☀️ أنا جاهز لأي سؤال عن سلايداتك.",
        "evening": "مساء النور! 🌙 أنا جاهز لأي سؤال عن سلايداتك.",
        "how": "الحمد لله تمام! 😊 أنا جاهز لأي سؤال عن سلايداتك.",
        "hello": "أهلاً! 👋 أنا جاهز لأي سؤال عن سلايداتك، وكمان فيه كويزات في تبويب Quiz.",
    },
    "en": {
        "salam": "Wa alaikum assalam! 👋 Ask me anything about your slides, or try the Quiz tab.",
        "thanks": "You're welcome! 😊 Ask me anything else about your slides.",
        "bye": "Bye! Good luck with your studying 📚",
        "morning": "Good morning! ☀️ Ask me anything about your slides.",
        "evening": "Good evening! 🌙 Ask me anything about your slides.",
        "how": "I'm doing well, thanks! 😊 Ask me anything about your slides.",
        "hello": "Hi! 👋 Ask me anything about your slides, or try the Quiz tab.",
    },
}
# When a message has several ("hi, thanks"), the reply that fits best.
_ORDER = ["salam", "thanks", "bye", "morning", "evening", "how", "hello"]
_ARABIC = re.compile(r"[\u0600-\u06FF]")


def normalize(text: str) -> str:
    text = _TASHKEEL.sub("", text.lower())
    text = re.sub("[أإآ]", "ا", text).replace("ة", "ه").replace("ى", "ي").replace("’", "'")
    text = _STRETCHED.sub(r"\1", text)
    return " ".join(_NOT_WORD.sub(" ", text.replace("'", "")).split())


def small_talk_reply(message: str) -> str | None:
    """A ready reply if the message is only a greeting, thanks or goodbye;
    None for anything else (even "hi, what is 3NF?")."""
    text = normalize(message)
    if not text or len(text) > 60:
        return None
    kinds = {_KIND[m.group(1)] for m in _PATTERN.finditer(text)}
    rest = set(_PATTERN.sub(" ", text).split()) - _FILLER
    if not kinds or rest:
        return None
    kind = next(k for k in _ORDER if k in kinds)
    return _REPLIES["ar" if _ARABIC.search(message) else "en"][kind]
