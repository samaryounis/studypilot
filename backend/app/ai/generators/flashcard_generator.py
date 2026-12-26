"""FlashcardGenerator: owns prompt P9. Writes flashcards from a few slides,
then drops cards that are empty, too long, repeated, or point at a source it
was not given."""

from dataclasses import dataclass

from app.ai.guards import clamp_text, wrap_untrusted
from app.ai.llm import LLMClient
from app.ai.prompt_registry import PromptRegistry
from app.ai.schemas import FlashcardBatchLLM
from app.ai.usage import course_of
from app.db.models import Chunk

PROMPT = "p9_flashcards"
SOURCE_CHARS = 14_000  # about 15 slides of text
FRONT_CHARS = 300
BACK_CHARS = 300
EXISTING_SHOWN = 40


@dataclass(frozen=True)
class CardDraft:
    front: str
    back: str
    card_type: str
    chunk: Chunk


@dataclass(frozen=True)
class CardBatch:
    cards: list[CardDraft]
    model: str
    prompt_version: str


def _norm(text: str) -> str:
    return " ".join(text.lower().split())


class FlashcardGenerator:
    def __init__(self, llm: LLMClient, prompts: PromptRegistry):
        self.llm = llm
        self.prompts = prompts

    async def generate(
        self, file_name: str, chunks: list[Chunk], n: int, existing_fronts: list[str]
    ) -> CardBatch:
        """Raises AIUnavailable when the AI is busy."""
        labels: dict[str, Chunk] = {}
        blocks: list[str] = []
        used = 0
        for chunk in chunks:
            label = f"C{len(labels) + 1}"
            block = self._block(label, file_name, chunk)
            if used + len(block) > SOURCE_CHARS and labels:
                break
            labels[label] = chunk
            blocks.append(block)
            used += len(block)

        existing = [clamp_text(f, 120) for f in existing_fronts[:EXISTING_SHOWN]]
        messages, version = self.prompts.render(
            PROMPT,
            n=str(n),
            existing_fronts="; ".join(existing) or "(none)",
            sources=wrap_untrusted("SOURCE", "\n\n".join(blocks)),
        )
        answer = await self.llm.generate_structured(
            "bulk",
            FlashcardBatchLLM,
            messages,
            prompt_version=version,
            feature="flashcards",
            course_id=course_of(labels.values()),
        )

        seen = {_norm(f) for f in existing_fronts}
        cards: list[CardDraft] = []
        for card in answer.cards:
            front, back = card.front.strip(), card.back.strip()
            chunk = labels.get(card.source.strip().strip("[]"))
            if not front or not back or chunk is None or _norm(front) in seen:
                continue
            seen.add(_norm(front))
            cards.append(
                CardDraft(
                    front=clamp_text(front, FRONT_CHARS),
                    back=clamp_text(back, BACK_CHARS),
                    card_type=card.card_type,
                    chunk=chunk,
                )
            )
            if len(cards) == n:
                break
        return CardBatch(cards, self.llm.model_for("bulk"), version)

    @staticmethod
    def _block(label: str, file_name: str, c: Chunk) -> str:
        pages = str(c.page_start) if c.page_start == c.page_end else f"{c.page_start}-{c.page_end}"
        title = c.title or c.section_title or "-"
        return f"[{label}] file: {file_name}, page: {pages}, title: {title}\n{c.text}"
