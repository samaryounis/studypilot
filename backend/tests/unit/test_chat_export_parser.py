"""Group chat exports: WhatsApp (Android, iPhone, Arabic phones), Telegram,
and removing phone numbers and emails."""

import json
from datetime import UTC, datetime

from app.domain.chat_export_parser import (
    chat_name,
    detect_format,
    filter_window,
    last_n_days,
    name_from_filename,
    parse_chat,
    redact_contacts,
)

TZ = "Africa/Cairo"

ANDROID = """21/12/2026, 21:41 - Messages and calls are end-to-end encrypted.
21/12/2026, 21:41 - Dr. Ahmed: Quiz 2 will be next Thursday
on chapters 3 and 4
21/12/2026, 21:45 - +20 100 123 4567: هو الكويز أونلاين؟
21/12/2026, 21:46 - Sara: <Media omitted>
22/12/2026, 08:05 - Sara: call me 01012345678 or sara@mail.com
"""

IOS = """\u200e[12/21/26, 9:41:05 PM] Dr. Ahmed: Assignment 1 due Sunday
[12/21/26, 9:43:10 PM] Omar: \u200eimage omitted
[12/21/26, 10:01:00 PM] Omar: ok thanks
"""

ARABIC_PHONE = """٢١\u200f/١٢\u200f/٢٠٢٦ ٩:٤١ م - منى: الميدتيرم يوم ٥ يناير
٢٢\u200f/١٢\u200f/٢٠٢٦ ١٢:١٠ ص - منى: تصبحوا على خير
"""

TELEGRAM_TEXT = """Dr. Ahmed, [21.12.26 21:41]
Project groups are due on Monday

Mona, [21.12.26 21:50]
تمام
"""


def test_whatsapp_android_multiline_system_and_media():
    chat = parse_chat(ANDROID, TZ)
    assert chat.format == "whatsapp_android"
    assert [(m.author, m.text) for m in chat.messages] == [
        ("Dr. Ahmed", "Quiz 2 will be next Thursday\non chapters 3 and 4"),
        ("A classmate", "هو الكويز أونلاين؟"),
        ("Sara", "call me [number removed] or [email removed]"),
    ]
    first = chat.messages[0].at
    assert first.isoformat() == "2026-12-21T21:41:00+02:00"


def test_whatsapp_iphone_us_dates_and_12_hour_time():
    chat = parse_chat(IOS, TZ)
    assert chat.format == "whatsapp_ios"
    assert [m.text for m in chat.messages] == ["Assignment 1 due Sunday", "ok thanks"]
    assert chat.messages[0].at.isoformat() == "2026-12-21T21:41:00+02:00"
    assert chat.messages[1].at.hour == 22


def test_whatsapp_on_an_arabic_phone():
    chat = parse_chat(ARABIC_PHONE, TZ)
    assert chat.format == "whatsapp_android"
    assert [(m.at.hour, m.author, m.text) for m in chat.messages] == [
        (21, "منى", "الميدتيرم يوم 5 يناير"),
        (0, "منى", "تصبحوا على خير"),
    ]


def test_telegram_text_and_json():
    chat = parse_chat(TELEGRAM_TEXT, TZ)
    assert chat.format == "telegram_text"
    assert [(m.author, m.text) for m in chat.messages] == [
        ("Dr. Ahmed", "Project groups are due on Monday"),
        ("Mona", "تمام"),
    ]
    data = {
        "name": "CS 311",
        "messages": [
            {"type": "service", "date": "2026-12-21T20:00:00", "action": "join"},
            {
                "type": "message",
                "date": "2026-12-21T21:41:00",
                "from": "Dr. Ahmed",
                "text": ["Lab is in ", {"type": "bold", "text": "room 204"}],
            },
            {"type": "message", "date": "2026-12-21T21:42:00", "from": "Mona", "text": ""},
        ],
    }
    chat = parse_chat(json.dumps(data), TZ)
    assert chat.format == "telegram_json"
    assert [(m.author, m.text) for m in chat.messages] == [("Dr. Ahmed", "Lab is in room 204")]
    assert chat.name == "CS 311"
    assert parse_chat(TELEGRAM_TEXT, TZ).name is None  # copied text has no name


def test_chat_names_from_file_names():
    assert name_from_filename("WhatsApp Chat with SE Batch 2026.txt") == "SE Batch 2026"
    assert name_from_filename("WhatsApp Chat - دفعة هندسة البرمجيات.zip") == "دفعة هندسة البرمجيات"
    assert name_from_filename("C:\\Downloads\\دردشة واتساب مع CS 311 (1).txt") == "CS 311"
    # Names that say nothing about the group.
    for generic in ("_chat.txt", "result.json", "messages.txt", "ChatExport_2026-12-22.zip", None):
        assert name_from_filename(generic) is None
    # A chat with an unsaved contact is named by their number: never kept.
    assert name_from_filename("WhatsApp Chat with +20 100 123 4567.txt") is None
    assert chat_name("Batch 26 – call 01001234567") == "Batch 26 – call [number removed]"


def test_unknown_text_gives_no_messages():
    assert detect_format("just some notes\nnothing here") == "unknown"
    assert parse_chat("hello", TZ).messages == []


def test_redaction_keeps_dates_and_short_numbers():
    text = "Quiz 21/12/2026 or 2026-12-21, room 204, call +20 10 1234 5678 / ٠١٢٣٤٥٦٧٨٩٠"
    assert redact_contacts(text) == (
        "Quiz 21/12/2026 or 2026-12-21, room 204, call [number removed] / [number removed]"
    )


def test_window_is_whole_local_days():
    now = datetime(2026, 12, 22, 6, 30, tzinfo=UTC)  # 08:30 in Cairo
    start, end = last_n_days(now, 2, TZ)
    assert start.isoformat() == "2026-12-21T00:00:00+02:00" and end == now
    chat = parse_chat(ANDROID, TZ)
    assert len(filter_window(chat.messages, *last_n_days(now, 1, TZ))) == 1
    assert len(filter_window(chat.messages, start, end)) == 3
