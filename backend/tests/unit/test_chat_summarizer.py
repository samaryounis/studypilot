"""P3 reads several chats: one block per chat, in time order inside each;
past the size limit the oldest messages of all the chats are left out."""

from datetime import UTC, datetime, timedelta

from app.ai.generators import chat_summarizer
from app.ai.generators.chat_summarizer import ChatSummarizer
from app.ai.prompt_registry import PromptRegistry
from app.domain.chat_export_parser import Message
from tests.fakes.llm import ScriptedLLM

EMPTY = {"short_summary": "Nothing much.", "deadlines": [], "action_items": [], "announcements": []}
T0 = datetime(2026, 12, 1, 8, tzinfo=UTC)


def msg(minutes: int, author: str, text: str) -> Message:
    return Message(T0 + timedelta(minutes=minutes), author, text)


async def _prompt(chats: list[tuple[str, list[Message]]]) -> tuple[int, str]:
    llm = ScriptedLLM(EMPTY)
    result = await ChatSummarizer(llm, PromptRegistry()).summarize(
        chats,
        courses=["CS 311"],
        tz="Africa/Cairo",
        now=T0,
        range_from=T0,
        range_to=T0 + timedelta(hours=1),
    )
    return result.used_messages, llm.calls[0][-1]["content"]


async def test_one_block_per_chat_in_time_order():
    whatsapp = [msg(0, "Omar", "Quiz on Sunday"), msg(30, "Sara", "which chapters?")]
    telegram = [msg(10, "TA Mariam", "Quiz on Sunday, chapters 3-4")]
    used, prompt = await _prompt([("SE Batch", whatsapp), ("SE Batch 2026", telegram)])
    assert used == 3
    first = prompt.index("=== Chat: SE Batch ===")
    second = prompt.index("=== Chat: SE Batch 2026 ===")
    assert first < prompt.index("Omar") < prompt.index("Sara") < second < prompt.index("Mariam")


async def test_past_the_limit_the_oldest_messages_of_all_chats_go(monkeypatch):
    monkeypatch.setattr(chat_summarizer, "MAX_CHARS", 70)  # two short lines
    one = [msg(0, "A", "oldest"), msg(20, "A", "newer")]
    two = [msg(10, "B", "old"), msg(30, "B", "newest")]
    used, prompt = await _prompt([("one", one), ("two", two)])
    assert used == 2 and "A: newer" in prompt and "B: newest" in prompt
    assert "oldest" not in prompt and "B: old\n" not in prompt
