"""Reads exported group chats (WhatsApp and Telegram) into messages, and
removes phone numbers and emails before anything is stored or sent to the
AI. Pure: no I/O; the caller unzips files and supplies the time zone.

Formats seen in the wild:
- WhatsApp Android: "21/12/2026, 21:41 - Name: text" (also "12/21/26, 9:41 PM",
  and on Arabic phones "٢١‏/١٢‏/٢٠٢٦ ٩:٤١ م - Name: text").
- WhatsApp iPhone:  "[21/12/2026, 9:41:05 PM] Name: text", often with an
  invisible left-to-right mark in front.
- Telegram JSON (Desktop "Export chat history", JSON): {"messages": [...]}.
- Telegram text copied from Desktop: "Name, [21.12.26 21:41]" then the text.
A line that does not start a message continues the one before it.

A chat's name comes from the export when it says it (Telegram's "name"),
else from the file's name ("WhatsApp Chat with SE Batch.txt").
"""

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

Format = Literal["whatsapp_android", "whatsapp_ios", "telegram_json", "telegram_text", "unknown"]


@dataclass(frozen=True)
class Message:
    at: datetime  # timezone-aware
    author: str
    text: str


@dataclass(frozen=True)
class ParsedChat:
    format: Format
    messages: list[Message]
    name: str | None = None  # the group's name, when the export says it (Telegram)


# ---- normalizing ----

_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
# Direction marks and other invisible characters WhatsApp puts around dates and names.
_INVISIBLE = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff\u00a0\u202f]")


def _clean(line: str) -> str:
    line = _INVISIBLE.sub(lambda m: " " if m.group() in "\u00a0\u202f" else "", line)
    return line.translate(_ARABIC_DIGITS)


# ---- WhatsApp ----

_DATE = r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2,4})"
_TIME = r"(\d{1,2}):(\d{2})(?::(\d{2}))?\s*([AaPp]\.?\s?[Mm]\.?|ص|م)?"
_ANDROID = re.compile(rf"^{_DATE},?\s+{_TIME}\s+[-–]\s+(.*)$")
_IOS = re.compile(rf"^\[{_DATE},?\s+{_TIME}\]\s+(.*)$")
_TG_TEXT = re.compile(
    r"^(.+?),\s*\[(\d{1,2})\.(\d{1,2})\.(\d{2,4})\s+(\d{1,2}):(\d{2})(?::\d{2})?\]$"
)

# Messages that carry nothing to summarize.
_SKIP = re.compile(
    r"^(<media omitted>|<.*omitted>|(image|video|audio|sticker|gif|document) omitted"
    r"|this message was deleted|you deleted this message|null"
    r"|تم حذف هذه الرسالة|لقد حذفت هذه الرسالة|<تم استبعاد الوسائط>|تم استبعاد الوسائط)$",
    re.IGNORECASE,
)


def _hour(h: int, marker: str | None) -> int:
    if not marker:
        return h
    pm = marker.lower().startswith("p") or marker == "م"
    if pm and h < 12:
        return h + 12
    if not pm and h == 12:
        return 0
    return h


def _year(y: int) -> int:
    return y + 2000 if y < 100 else y


def _day_first(rows: Iterable[tuple[int, int]]) -> bool:
    """Is the date day/month (Egypt, most of the world) or month/day (US
    phones)? Decided by any part over 12; day/month when nothing tells."""
    for a, b in rows:
        if a > 12:
            return True
        if b > 12:
            return False
    return True


def _parse_whatsapp(lines: list[str], pattern: re.Pattern, zone: ZoneInfo) -> list[Message]:
    matches = [pattern.match(line) for line in lines]
    day_first = _day_first((int(m.group(1)), int(m.group(2))) for m in matches if m)
    messages: list[tuple[datetime, str, list[str]]] = []
    for line, m in zip(lines, matches, strict=True):
        if m is None:
            if messages:
                messages[-1][2].append(line)
            continue
        a, b, y, hh, mm, _ss, marker, rest = m.groups()
        day, month = (int(a), int(b)) if day_first else (int(b), int(a))
        try:
            at = datetime(_year(int(y)), month, day, _hour(int(hh), marker), int(mm), tzinfo=zone)
        except ValueError:
            if messages:
                messages[-1][2].append(line)
            continue
        author, sep, text = rest.partition(": ")
        if not sep:  # "X joined", "Messages are end-to-end encrypted"...
            messages.append((at, "", []))
            continue
        messages.append((at, author.strip(), [text]))
    return _finish(messages)


def _parse_telegram_text(lines: list[str], zone: ZoneInfo) -> list[Message]:
    messages: list[tuple[datetime, str, list[str]]] = []
    for line in lines:
        m = _TG_TEXT.match(line.strip())
        if m:
            author, d, mo, y, hh, mm = m.groups()
            try:
                at = datetime(_year(int(y)), int(mo), int(d), int(hh), int(mm), tzinfo=zone)
            except ValueError:
                at = None
            if at is not None:
                messages.append((at, author.strip(), []))
                continue
        if messages:
            messages[-1][2].append(line)
    return _finish(messages)


def _telegram_json_text(value: object) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "".join(
            part if isinstance(part, str) else str(part.get("text", ""))
            for part in value
            if isinstance(part, str | dict)
        )
    return ""


def _parse_telegram_json(data: dict, zone: ZoneInfo) -> list[Message]:
    out: list[tuple[datetime, str, list[str]]] = []
    for item in data.get("messages", []):
        if not isinstance(item, dict) or item.get("type") != "message":
            continue
        try:
            at = datetime.fromisoformat(str(item.get("date")))
        except ValueError:
            continue
        at = at.replace(tzinfo=zone) if at.tzinfo is None else at
        author = str(item.get("from") or "")
        out.append((at, author, [_telegram_json_text(item.get("text"))]))
    return _finish(out)


def _finish(raw: list[tuple[datetime, str, list[str]]]) -> list[Message]:
    messages = []
    for at, author, parts in raw:
        text = "\n".join(parts).strip()
        if not author or not text or _SKIP.match(text):
            continue
        messages.append(Message(at=at, author=author, text=text))
    return messages


def detect_format(text: str) -> Format:
    stripped = text.lstrip("\ufeff \n\t")
    if stripped.startswith("{"):
        try:
            data = json.loads(stripped)
        except ValueError:
            return "unknown"
        return "telegram_json" if isinstance(data, dict) and "messages" in data else "unknown"
    lines = [_clean(line) for line in text.splitlines()[:200] if line.strip()]
    counts = {
        "whatsapp_ios": sum(1 for line in lines if _IOS.match(line)),
        "whatsapp_android": sum(1 for line in lines if _ANDROID.match(line)),
        "telegram_text": sum(1 for line in lines if _TG_TEXT.match(line.strip())),
    }
    best = max(counts, key=lambda k: counts[k])
    return best if counts[best] > 0 else "unknown"  # type: ignore[return-value]


def parse_chat(text: str, tz: str) -> ParsedChat:
    """Messages in time order. The export's times are the exporting phone's
    local times; they are read in the student's time zone."""
    zone = ZoneInfo(tz)
    fmt = detect_format(text)
    name = None
    if fmt == "telegram_json":
        data = json.loads(text.lstrip("\ufeff"))
        messages = _parse_telegram_json(data, zone)
        name = chat_name(data["name"]) if isinstance(data.get("name"), str) else None
    elif fmt == "unknown":
        messages = []
    else:
        lines = [_clean(line) for line in text.splitlines()]
        if fmt == "telegram_text":
            messages = _parse_telegram_text(lines, zone)
        else:
            pattern = _IOS if fmt == "whatsapp_ios" else _ANDROID
            messages = _parse_whatsapp(lines, pattern, zone)
    messages = [Message(m.at, redact_author(m.author), redact_contacts(m.text)) for m in messages]
    messages.sort(key=lambda m: m.at)
    return ParsedChat(format=fmt, messages=messages, name=name)


# ---- the chat's name ----

_NAME_PREFIX = re.compile(
    r"^(whatsapp chat (with|-|–|—)|(دردشة|محادثة) (واتساب|whatsapp) مع)\s*", re.IGNORECASE
)
_GENERIC_NAMES = {"", "_chat", "chat", "result", "messages", "whatsapp chat", "export"}


def chat_name(name: str | None) -> str | None:
    """A group's name fit to show and keep: no phone numbers or emails, and
    nothing when only a number is left (a chat with an unsaved contact)."""
    if not name:
        return None
    cleaned = redact_contacts(" ".join(_INVISIBLE.sub(" ", name).split()))
    letters = cleaned.replace("number removed", "").replace("email removed", "")
    if not re.search(r"[^\W\d_]", letters):
        return None
    return cleaned[:80].strip() or None


def name_from_filename(filename: str | None) -> str | None:
    """The group's name in an export's file name: "WhatsApp Chat with SE
    Batch.txt" (Android), "WhatsApp Chat - SE Batch.zip" (iPhone). Generic
    names ("_chat.txt", Telegram's "result.json") say nothing."""
    if not filename:
        return None
    stem = re.split(r"[\\/]", filename)[-1]
    stem = re.sub(r"\.(txt|zip|json)$", "", stem, flags=re.IGNORECASE)
    stem = re.sub(r"\s*\(\d+\)$", "", stem)  # "… (1)": downloaded twice
    stem = _NAME_PREFIX.sub("", " ".join(_INVISIBLE.sub(" ", stem).split()))
    if stem.casefold() in _GENERIC_NAMES or stem.casefold().startswith("chatexport"):
        return None
    return chat_name(stem)


# ---- privacy ----

_EMAIL = re.compile(r"[\w.+\-]+@[\w\-]+\.[\w.\-]+")
# Phone numbers: 8+ digits, maybe with +, spaces, dashes, dots or brackets between.
_PHONE = re.compile(r"(?<![\w])\+?\(?\d[\d\s().\-]{6,}\d(?![\w])")


_DATE_LIKE = re.compile(r"\d{1,4}[.\-]\d{1,2}[.\-]\d{1,4}")


def _is_phone(candidate: str) -> bool:
    candidate = candidate.strip()
    if _DATE_LIKE.fullmatch(candidate):  # 2026-12-21, 21.12.2026
        return False
    return sum(ch.isdigit() for ch in candidate) >= 8


def redact_contacts(text: str) -> str:
    """Removes emails and phone numbers (8 or more digits). Dates such as
    21/12/2026, 21.12.2026 or 2026-12-21 stay."""
    text = _EMAIL.sub("[email removed]", text.translate(_ARABIC_DIGITS))
    return _PHONE.sub(lambda m: "[number removed]" if _is_phone(m.group()) else m.group(), text)


def redact_author(author: str) -> str:
    """A sender saved only as a phone number shows as "A classmate"."""
    return (
        "A classmate" if _is_phone(author) and not re.search(r"[^\d\s+()\-.~]", author) else author
    )


# ---- windows ----


def last_n_days(now: datetime, n: int, tz: str) -> tuple[datetime, datetime]:
    """From local midnight n-1 days ago until now: "1 day" is today so far."""
    zone = ZoneInfo(tz)
    local_today = now.astimezone(zone).date()
    start = datetime.combine(local_today - timedelta(days=n - 1), time(0, 0), zone)
    return start, now


def filter_window(messages: list[Message], start: datetime, end: datetime) -> list[Message]:
    return [m for m in messages if start <= m.at <= end]


def local_dates(messages: list[Message], tz: str) -> tuple[date, date] | None:
    if not messages:
        return None
    zone = ZoneInfo(tz)
    return messages[0].at.astimezone(zone).date(), messages[-1].at.astimezone(zone).date()
