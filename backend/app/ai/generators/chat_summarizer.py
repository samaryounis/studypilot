"""ChatSummarizer: owns prompt P3. Turns the same days of one or more group
chats (already without phone numbers and emails) into one summary with
deadlines, action items and announcements. Each chat is its own block, so
replies stay next to what they answer. Dates stay as the model wrote them; the
service turns them into times in the student's zone."""

from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from app.ai.guards import clamp_text, wrap_untrusted
from app.ai.llm import LLMClient
from app.ai.prompt_registry import PromptRegistry
from app.ai.schemas import ChatSummaryLLM
from app.domain.chat_export_parser import Message

PROMPT = "p3_chat_summary"
# About 40k tokens: three busy days of a class group. Past that the oldest
# messages of all the chats are left out (the newest ones matter most).
MAX_CHARS = 150_000
NAME_CHARS = 80
MESSAGE_CHARS = 1_500
MAX_ITEMS = 15


@dataclass(frozen=True)
class SummaryResult:
    summary: ChatSummaryLLM
    used_messages: int
    model: str
    prompt_version: str


def _line(m: Message, zone: ZoneInfo) -> str:
    local = m.at.astimezone(zone)
    text = clamp_text(" ".join(m.text.split()), MESSAGE_CHARS)
    return f"[{local:%Y-%m-%d %a %H:%M}] {m.author}: {text}"


class ChatSummarizer:
    def __init__(self, llm: LLMClient, prompts: PromptRegistry):
        self.llm = llm
        self.prompts = prompts

    async def summarize(
        self,
        chats: list[tuple[str, list[Message]]],
        *,
        courses: list[str],
        tz: str,
        now: datetime,
        range_from: datetime,
        range_to: datetime,
    ) -> SummaryResult:
        """chats: (the chat's name, its messages in time order). Raises
        AIUnavailable when the AI is busy."""
        zone = ZoneInfo(tz)
        newest_first = sorted(
            ((m, i) for i, (_, messages) in enumerate(chats) for m in messages),
            key=lambda pair: pair[0].at,
            reverse=True,
        )
        picked: list[list[tuple[datetime, str]]] = [[] for _ in chats]
        used = count = 0
        for m, i in newest_first:  # until the budget is spent
            line = _line(m, zone)
            if used + len(line) > MAX_CHARS and count:
                break
            picked[i].append((m.at, line))
            used += len(line) + 1
            count += 1
        blocks = []
        for (name, _), lines in zip(chats, picked, strict=True):
            if lines:
                lines.sort(key=lambda pair: pair[0])
                title = clamp_text(" ".join(name.split()), NAME_CHARS)
                blocks.append(f"=== Chat: {title} ===\n" + "\n".join(line for _, line in lines))

        local_now = now.astimezone(zone)
        rendered, version = self.prompts.render(
            PROMPT,
            courses="; ".join(clamp_text(c, 120) for c in courses) or "(none)",
            range_from=f"{range_from.astimezone(zone):%Y-%m-%d %H:%M}",
            range_to=f"{range_to.astimezone(zone):%Y-%m-%d %H:%M}",
            weekday=f"{local_now:%A}",
            today=local_now.date().isoformat(),
            timezone=tz,
            messages=wrap_untrusted("CHAT", "\n\n".join(blocks)),
        )
        summary = await self.llm.generate_structured(
            "chat", ChatSummaryLLM, rendered, prompt_version=version, feature="summary"
        )
        summary.deadlines = summary.deadlines[:MAX_ITEMS]
        summary.action_items = summary.action_items[:MAX_ITEMS]
        summary.announcements = summary.announcements[:MAX_ITEMS]
        return SummaryResult(summary, count, self.llm.model_for("chat"), version)
