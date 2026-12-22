"""ChatSummarizer: owns prompt P3. Turns a window of group chat messages
(already without phone numbers and emails) into a summary with deadlines,
action items and announcements. Dates stay as the model wrote them; the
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
# messages are left out (the newest ones matter most).
MAX_CHARS = 150_000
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
        messages: list[Message],
        *,
        courses: list[str],
        tz: str,
        now: datetime,
        range_from: datetime,
        range_to: datetime,
    ) -> SummaryResult:
        """Raises AIUnavailable when the AI is busy."""
        zone = ZoneInfo(tz)
        lines: list[str] = []
        used = 0
        for m in reversed(messages):  # newest first, until the budget is spent
            line = _line(m, zone)
            if used + len(line) > MAX_CHARS and lines:
                break
            lines.append(line)
            used += len(line) + 1
        lines.reverse()

        local_now = now.astimezone(zone)
        rendered, version = self.prompts.render(
            PROMPT,
            courses="; ".join(clamp_text(c, 120) for c in courses) or "(none)",
            range_from=f"{range_from.astimezone(zone):%Y-%m-%d %H:%M}",
            range_to=f"{range_to.astimezone(zone):%Y-%m-%d %H:%M}",
            weekday=f"{local_now:%A}",
            today=local_now.date().isoformat(),
            timezone=tz,
            messages=wrap_untrusted("CHAT", "\n".join(lines)),
        )
        summary = await self.llm.generate_structured(
            "chat", ChatSummaryLLM, rendered, prompt_version=version
        )
        summary.deadlines = summary.deadlines[:MAX_ITEMS]
        summary.action_items = summary.action_items[:MAX_ITEMS]
        summary.announcements = summary.announcements[:MAX_ITEMS]
        return SummaryResult(summary, len(lines), self.llm.model_for("chat"), version)
