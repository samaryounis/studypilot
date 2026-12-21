"""GroundedAnswerer: the conductor of RAG (spec §5.2.2-5.2.3).

retrieve -> relevance gate -> LLM (P2) -> verify markers -> citations.
"Grounded or silent": if the materials don't support an answer, the student
gets a fixed not-found message, never a guess. The one exception is small talk
("hi", "thanks", "what can you do?"): when a message finds nothing in the
slides, P7 decides whether it is small talk and, if so, writes a short friendly
reply (status "chat", no citations). It never answers a real question.
"""

import re
from collections.abc import Sequence
from uuid import UUID

from app.ai.guards import neutralize_delimiters, verify_markers, wrap_untrusted
from app.ai.llm import LLMClient
from app.ai.prompt_registry import PromptRegistry
from app.ai.rag.citations import CitationBuilder
from app.ai.rag.context_builder import ContextBuilder
from app.ai.rag.retriever import HybridRetriever, passes_gate
from app.ai.schemas import ConversationLLM, GroundedAnswerLLM
from app.core.errors import AppError
from app.core.types import GroundedResult, SourceBundle

PROMPT = "p2_grounded_answer"
CONVERSATION_PROMPT = "p7_conversation"

NOT_FOUND_MESSAGE = (
    "I couldn't find this in your uploaded materials. Try rephrasing, check the "
    "file list, or ask your professor. I won't guess."
)
NOT_FOUND_MESSAGE_AR = (
    "ملقتش ده في السلايدات اللي رفعتيها. جربي تكتبي السؤال بطريقة تانية، "
    "أو اتأكدي إن الملف اترفع، أو اسألي الدكتور. مش هخمّن إجابة."
)
_ARABIC = re.compile(r"[\u0600-\u06FF]")


def answer_language(text: str) -> str:
    """Decided in code, not left to the model: with Arabic slides, models tend
    to drift into Arabic for an English question."""
    if _ARABIC.search(text):
        return "Arabic"
    if re.search(r"[A-Za-z]", text):
        return "English"
    return "the language of the student's message"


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
        self, question: str, course_ids: Sequence[UUID], material_id: UUID | None = None
    ) -> GroundedResult:
        retrieval = await self.retriever.retrieve(question, course_ids, material_id=material_id)
        if not passes_gate(retrieval, self.min_similarity):
            # Nothing relevant: small talk gets a reply, anything else not-found.
            return await self._small_talk_or_not_found(question)

        bundle = self.context.build(retrieval.chunks, self.max_context_tokens)
        messages, version = self.prompts.render(
            PROMPT,
            question=neutralize_delimiters(question),
            sources=bundle.rendered_text,
            language=answer_language(question),
        )
        # One automatic retry if the model claims an answer without a valid citation.
        for _ in range(2):
            llm_result = await self.llm.generate_structured(
                "chat", GroundedAnswerLLM, messages, prompt_version=version
            )
            result = self._finalize(llm_result, bundle, version)
            if result is not None:
                if result.status == "not_found":
                    return await self._small_talk_or_not_found(question, version)
                return result
        # Two answers with no real citation: often small talk ("hi") that hit a
        # keyword in the slides. Let P7 decide; it never answers a real question.
        return await self._small_talk_or_not_found(question, version)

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
        self, question: str, version: str | None = None
    ) -> GroundedResult:
        messages, p7_version = self.prompts.render(
            CONVERSATION_PROMPT,
            message=wrap_untrusted("MESSAGE", question),
            language=answer_language(question),
        )
        try:
            verdict = await self.llm.generate_structured(
                "chat", ConversationLLM, messages, prompt_version=p7_version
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
