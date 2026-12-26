"""SlidesAssistant: "show me the slides about X" in the chat (spec F5). The
slides are found by the plain search, with no AI, and the reply is written
by code: a sentence, then links to those slides in the order of the course.
So it can state nothing the slides don't, and costs no AI call (only the
search's embedding). Messages that are not such requests never reach it."""

from dataclasses import dataclass, replace
from uuid import UUID

from app.ai.rag.citations import CitationBuilder
from app.ai.rag.retriever import CANDIDATES_PER_SEARCH, HybridRetriever, slides_about
from app.core.types import Citation, ScoredChunk
from app.domain.path_planner import isolate
from app.domain.slide_ranges import FoundSlides, SlideRun, reading_order
from app.domain.slides_intent import slides_request
from app.repositories.material_repo import MaterialRepository
from app.services.access_service import AccessService

MAX_LINKS = 8  # spec §5.3.2: search_materials returns at most 8
TITLES_CHARS = 160


@dataclass(frozen=True)
class SlidesReply:
    text: str
    citations: list[Citation]  # one per link, in the order shown


class SlidesAssistant:
    def __init__(
        self,
        retriever: HybridRetriever,
        materials: MaterialRepository,
        access: AccessService,
        *,
        min_similarity: float,
    ):
        self.retriever = retriever
        self.materials = materials
        self.access = access
        self.min_similarity = min_similarity
        self.citations = CitationBuilder()

    async def reply(
        self, user_id: UUID, course_id: UUID, message: str, material_id: UUID | None = None
    ) -> SlidesReply | None:
        """The slides about the topic she asked for, in this course (or only
        in the file she picked); None if the message asks for something else."""
        request = slides_request(message)
        if request is None:
            return None
        # Like the tutor's answers, searches wait while this course's mock exam runs.
        await self.access.ensure_not_in_exam(user_id, course_id)
        result = await self.retriever.retrieve(
            request.topic, [course_id], material_id=material_id, top_k=2 * CANDIDATES_PER_SEARCH
        )
        matches = slides_about(result, request.topic, self.min_similarity)
        topic = f"“{isolate(request.topic)}”"
        if not matches.hits:
            where = "the file you picked" if material_id else "this course's files"
            tip = " To look in all of them, choose All files." if material_id else ""
            return SlidesReply(f"I couldn't find slides about {topic} in {where}.{tip}", [])

        place = {m.id: i for i, m in enumerate(await self.materials.list_for_course(course_id))}
        found = [
            FoundSlides(
                file=hit.chunk.material_id,
                file_order=place.get(hit.chunk.material_id, len(place)),
                page_start=hit.chunk.page_start,
                page_end=hit.chunk.page_end,
                rank=rank,
                item=hit,
            )
            for rank, hit in enumerate(matches.hits)
        ]
        runs, more = reading_order(found, MAX_LINKS)
        if not matches.by_words:
            lead = f"No slide uses the words {topic}; these are the closest in meaning"
        elif more:
            count = len(runs)
            lead = f"{topic} comes up on many slides; these are the {count} that mention it most"
        else:
            lead = f"Here are the slides that mention {topic}"
        return SlidesReply(
            f"{lead}, in the order they come in the course:",
            [self._citation(run, number) for number, run in enumerate(runs, start=1)],
        )

    def _citation(self, run: SlideRun, number: int) -> Citation:
        """One link: from the run's first slide to its last, under the titles
        of its slides (or the start of its text, when they have none)."""
        first: ScoredChunk = run.items[0]
        cited = self.citations.for_chunk(first.chunk, first.file_name, marker=f"S{number}")
        titles = list(dict.fromkeys(t for hit in run.items if (t := _title(hit))))
        snippet = " · ".join(titles)
        if len(snippet) > TITLES_CHARS:
            snippet = snippet[: TITLES_CHARS - 1].rstrip(" ·") + "…"
        return replace(cited, page_end=run.page_end, snippet=snippet or cited.snippet)


def _title(hit: ScoredChunk) -> str:
    """The slide's own heading, else the heading of its part of the lecture."""
    return " ".join((hit.chunk.title or hit.chunk.section_title or "").split())
