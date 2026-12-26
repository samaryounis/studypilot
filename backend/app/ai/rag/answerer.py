"""GroundedAnswerer: the conductor of RAG (spec §5.2.2-5.2.3).

retrieve -> relevance gate -> LLM (P2) -> verify markers -> citations.
"Grounded or silent": if the materials don't support an answer, the student
gets a fixed not-found message, never a guess. The one exception is small talk
("hi", "thanks", "what can you do?"): when a message finds nothing in the
slides, P7 decides whether it is small talk and, if so, writes a short friendly
reply (status "chat", no citations). It never answers a real question.

Conversation: with earlier messages, P8 first rewrites a follow-up ("explain
it again", "and 3NF?") into a standalone question, which is what gets
searched. P2 and P7 also see the recent messages, as context, never as a
source of facts.

Streaming: stream() yields AnswerDraft previews while P2 writes, then the
checked GroundedResult. The checks (citations, not-found, small talk) run on
the finished answer, so the final result can replace the preview.
"""

import re
from collections.abc import AsyncIterator, Sequence
from typing import Any
from uuid import UUID

from app.ai.guards import clamp_text, neutralize_delimiters, verify_markers, wrap_untrusted
from app.ai.llm import LLMClient
from app.ai.prompt_registry import PromptRegistry
from app.ai.rag.citations import CitationBuilder
from app.ai.rag.context_builder import ContextBuilder
from app.ai.rag.retriever import HybridRetriever, passes_gate
from app.ai.schemas import ConversationLLM, GroundedAnswerLLM, StandaloneQuestionLLM
from app.ai.usage import Feature
from app.core.errors import AppError
from app.core.types import AnswerDraft, ChatTurn, GroundedResult, SourceBundle
from app.domain.small_talk import small_talk_reply

PROMPT = "p2_grounded_answer"
CONVERSATION_PROMPT = "p7_conversation"
STANDALONE_PROMPT = "p8_standalone_question"
HISTORY_TURN_CHARS = 1500  # long answers are cut; the start says what they were about

NOT_FOUND_MESSAGE = (
    "I couldn't find this in your uploaded materials. Try rephrasing, check the "
    "file list, or ask your professor. I won't guess."
)
NOT_FOUND_MESSAGE_AR = (
    "ملقتش ده في السلايدات اللي رفعتيها. جربي تكتبي السؤال بطريقة تانية، "
    "أو اتأكدي إن الملف اترفع، أو اسألي الدكتور. مش هخمّن إجابة."
)
_ARABIC = re.compile(r"[\u0600-\u06FF]")
_MARKER = re.compile(r"\[S\d+\]")


def answer_language(text: str) -> str:
    """Decided in code, not left to the model: with Arabic slides, models tend
    to drift into Arabic for an English question."""
    if _ARABIC.search(text):
        return "Arabic"
    if re.search(r"[A-Za-z]", text):
        return "English"
    return "the language of the student's message"


def render_history(history: Sequence[ChatTurn]) -> str:
    """The earlier messages as one untrusted block ("" when there are none).
    Old [S#] markers are removed: they pointed at an earlier set of sources."""
    if not history:
        return ""
    lines = [
        f"{'Student' if turn.role == 'user' else 'Tutor'}: "
        f"{clamp_text(_MARKER.sub('', turn.text).strip(), HISTORY_TURN_CHARS)}"
        for turn in history
    ]
    return "EARLIER CONVERSATION (context only, not a source):\n" + wrap_untrusted(
        "HISTORY", "\n\n".join(lines)
    )


def _language(question: str, history: Sequence[ChatTurn]) -> str:
    """Language of the message; for "?" or "👍", that of the student's last one."""
    for text in [question, *(t.text for t in reversed(history) if t.role == "user")]:
        if _ARABIC.search(text) or re.search(r"[A-Za-z]", text):
            return answer_language(text)
    return answer_language(question)


class GroundedAnswerer:
    def __init__(
        self,
        retriever: HybridRetriever,
        llm: LLMClient,
        prompts: PromptRegistry,
        min_similarity: float,
        max_context_tokens: int,
        context: ContextBuilder | None = None,
        citations: CitationBuilder | None = None,
    ):
        self.retriever = retriever
        self.llm = llm
        self.prompts = prompts
        self.min_similarity = min_similarity
        self.max_context_tokens = max_context_tokens
        self.context = context or ContextBuilder()
        self.citations = citations or CitationBuilder()

    async def answer(
        self,
        question: str,
        course_ids: Sequence[UUID],
        material_id: UUID | None = None,
        history: Sequence[ChatTurn] = (),
        feature: Feature = "chat",
    ) -> GroundedResult:
        """The checked answer, without the previews."""
        async for item in self.stream(question, course_ids, material_id, history, feature):
            if isinstance(item, GroundedResult):
                return item
        raise AssertionError("stream() always ends with a GroundedResult")

    async def stream(
        self,
        question: str,
        course_ids: Sequence[UUID],
        material_id: UUID | None = None,
        history: Sequence[ChatTurn] = (),
        feature: Feature = "chat",
    ) -> AsyncIterator[AnswerDraft | GroundedResult]:
        """feature: what the AI calls are logged as ("ask" for the admin's
        search page)."""
        # "hi", "thanks": answered at once, without searching or the AI.
        quick = small_talk_reply(question)
        if quick is not None:
            yield GroundedResult(status="chat", answer=quick, citations=[], prompt_version=None)
            return
        usage = {"feature": feature, "course_id": course_ids[0] if len(course_ids) == 1 else None}
        history_block = render_history(history)
        language = _language(question, history)
        query = (
            await self._standalone_question(question, history_block, usage) if history else question
        )
        retrieval = await self.retriever.retrieve(query, course_ids, material_id=material_id)
        if not passes_gate(retrieval, self.min_similarity):
            # Nothing relevant: small talk gets a reply, anything else not-found.
            yield await self._small_talk_or_not_found(question, history_block, language, usage)
            return

        bundle = self.context.build(retrieval.chunks, self.max_context_tokens)
        messages, version = self.prompts.render(
            PROMPT,
            history=history_block,
            question=neutralize_delimiters(question),
            sources=bundle.rendered_text,
            language=language,
        )
        # One automatic retry if the model claims an answer without a valid citation.
        for _ in range(2):
            llm_result: GroundedAnswerLLM | None = None
            async for item in self.llm.stream_structured(
                "chat", GroundedAnswerLLM, messages, prompt_version=version, **usage
            ):
                if isinstance(item, GroundedAnswerLLM):
                    llm_result = item
                elif item.get("status") in ("answered", "partial") and item.get("answer"):
                    yield AnswerDraft(str(item["answer"]))
            assert llm_result is not None  # stream_structured ends with the model or raises
            result = self._finalize(llm_result, bundle, version)
            if result is not None:
                if result.status == "not_found":
                    result = await self._small_talk_or_not_found(
                        question, history_block, language, usage, version
                    )
                yield result
                return
        # Two answers with no real citation: often small talk ("hi") that hit a
        # keyword in the slides. Let P7 decide; it never answers a real question.
        yield await self._small_talk_or_not_found(question, history_block, language, usage, version)

    async def _standalone_question(
        self, question: str, history_block: str, usage: dict[str, Any]
    ) -> str:
        """The follow-up rewritten to stand alone, for retrieval only. If the AI
        is busy or returns nothing, the message itself is searched."""
        messages, version = self.prompts.render(
            STANDALONE_PROMPT,
            history=history_block,
            message=wrap_untrusted("MESSAGE", question),
        )
        try:
            result = await self.llm.generate_structured(
                "chat", StandaloneQuestionLLM, messages, prompt_version=version, **usage
            )
        except AppError:
            return question
        return result.question.strip() or question

    def _finalize(
        self, llm_result: GroundedAnswerLLM, bundle: SourceBundle, version: str
    ) -> GroundedResult | None:
        """A checked result, or None when the answer had no valid citation."""
        if llm_result.status == "not_found":
            return GroundedResult(
                status="not_found", answer="", citations=[], prompt_version=version
            )
        verified = verify_markers(llm_result.answer, set(bundle.labels))
        if not verified.ok:
            return None
        return GroundedResult(
            status=llm_result.status,
            answer=verified.cleaned_answer,
            citations=self.citations.from_markers(verified.valid_markers, bundle),
            missing_info=llm_result.missing_info if llm_result.status == "partial" else None,
            prompt_version=version,
        )

    async def _small_talk_or_not_found(
        self,
        question: str,
        history_block: str,
        language: str,
        usage: dict[str, Any],
        version: str | None = None,
    ) -> GroundedResult:
        messages, p7_version = self.prompts.render(
            CONVERSATION_PROMPT,
            history=history_block,
            message=wrap_untrusted("MESSAGE", question),
            language=language,
        )
        try:
            verdict = await self.llm.generate_structured(
                "chat", ConversationLLM, messages, prompt_version=p7_version, **usage
            )
        except AppError:  # AI busy: the fixed message is still a correct reply
            return self._not_found(question, version)
        if verdict.kind == "small_talk" and verdict.reply.strip():
            return GroundedResult(
                status="chat", answer=verdict.reply.strip(), citations=[], prompt_version=p7_version
            )
        return self._not_found(question, version)

    @staticmethod
    def _not_found(question: str, version: str | None = None) -> GroundedResult:
        # Fixed text, not written by the LLM; Arabic for a question in Arabic.
        message = NOT_FOUND_MESSAGE_AR if _ARABIC.search(question) else NOT_FOUND_MESSAGE
        return GroundedResult(
            status="not_found", answer=message, citations=[], prompt_version=version
        )
