"""GroundedAnswerer: the conductor of RAG (spec §5.2.2-5.2.3).

retrieve -> relevance gate -> LLM (P2) -> verify markers -> citations.
"Grounded or silent": if the materials don't support an answer, the student
gets a fixed not-found message, never a guess.
"""

from collections.abc import Sequence
from uuid import UUID

from app.ai.guards import neutralize_delimiters, verify_markers
from app.ai.llm import LLMClient
from app.ai.prompt_registry import PromptRegistry
from app.ai.rag.citations import CitationBuilder
from app.ai.rag.context_builder import ContextBuilder
from app.ai.rag.retriever import HybridRetriever, passes_gate
from app.ai.schemas import GroundedAnswerLLM
from app.core.types import GroundedResult, SourceBundle

PROMPT = "p2_grounded_answer"

NOT_FOUND_MESSAGE = (
    "I couldn't find this in your uploaded materials. Try rephrasing, check the "
    "file list, or ask your professor. I won't guess."
)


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
            return self._not_found()  # no LLM call: faster, cheaper, cannot hallucinate

        bundle = self.context.build(retrieval.chunks, self.max_context_tokens)
        messages, version = self.prompts.render(
            PROMPT, question=neutralize_delimiters(question), sources=bundle.rendered_text
        )
        # One automatic retry if the model claims an answer without a valid citation.
        for _ in range(2):
            llm_result = await self.llm.generate_structured(
                "chat", GroundedAnswerLLM, messages, prompt_version=version
            )
            result = self._finalize(llm_result, bundle, version)
            if result is not None:
                return result
        return self._not_found(version)

    def _finalize(
        self, llm_result: GroundedAnswerLLM, bundle: SourceBundle, version: str
    ) -> GroundedResult | None:
        """A checked result, or None when the answer had no valid citation."""
        if llm_result.status == "not_found":
            return self._not_found(version)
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

    @staticmethod
    def _not_found(version: str | None = None) -> GroundedResult:
        # Fixed text, not written by the LLM.
        return GroundedResult(
            status="not_found", answer=NOT_FOUND_MESSAGE, citations=[], prompt_version=version
        )
