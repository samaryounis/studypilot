"""StudySessionService (L4): Study Partner Mode (spec §5.4, F9).

A plain state machine; the order, when a section is finished and the scores
are code, the AI only writes and grades the quiz questions. A session goes
section by section: reading the slides, then the section's quiz, then on to
the next section, until the path ends or the student ends it. Everything is
stored as it happens, so she can close the page and resume later.

A section counts as completed once its quiz is finished (spec §5.7); when all
of a topic's sections are, the topic is marked done on the roadmap. Answers
already update mastery, Review and stats on their own (QuizService).
"""

import re
import unicodedata
from uuid import UUID

from app.ai.rag.retriever import HybridRetriever, passes_gate
from app.core.clock import Clock
from app.core.errors import Conflict, NotFound, ValidationFailed
from app.db.models import StudySession, StudySessionSection
from app.db.models.progress import OPEN_STATES
from app.domain.path_planner import (
    SECTION_QUIZ,
    PathTopic,
    SectionResult,
    build_study_path,
    explain_order,
    next_steps,
    preferred_difficulty,
    section_title,
    session_totals,
)
from app.repositories.attempt_repo import AttemptRepository
from app.repositories.chunk_repo import ChunkRepository
from app.repositories.material_repo import MaterialRepository
from app.repositories.quiz_repo import QuizRepository
from app.repositories.study_session_repo import StudySessionRepository
from app.repositories.topic_repo import TopicRepository
from app.schemas.quiz import QuizCreate
from app.schemas.roadmap import TopicOut
from app.schemas.study import (
    SectionCompleteOut,
    SessionSummaryOut,
    StudySectionOut,
    StudySessionBriefOut,
    StudySessionOut,
    StudyStartRequest,
)
from app.services.quiz_service import QuizService
from app.services.roadmap_service import RoadmapService

BUILDING = "Your slides are still being organized into topics. Try again in a minute."
NO_TOPICS = "This course has no topics yet. Upload slides first, then study them here."
ALL_MASTERED = (
    "You already know every topic here well (80% or more). "
    "Pick a topic on the roadmap to study it again."
)
ENDED = "This study session has ended."
REPLACED = "You started a newer study session in this course."
NOT_CURRENT = "That isn't the section you're on."
QUIZ_FIRST = "Finish this section's quiz first."
READ_FIRST = "Finish reading this section first."


class StudySessionService:
    def __init__(
        self,
        *,
        sessions: StudySessionRepository,
        roadmap: RoadmapService,
        topics: TopicRepository,
        quizzes: QuizService,
        quiz_repo: QuizRepository,
        attempts: AttemptRepository,
        chunks: ChunkRepository,
        materials: MaterialRepository,
        retriever: HybridRetriever | None,
        clock: Clock,
        min_similarity: float = 0.0,
    ):
        self.sessions = sessions
        self.roadmap = roadmap
        self.topics = topics
        self.quizzes = quizzes
        self.quiz_repo = quiz_repo
        self.attempts = attempts
        self.chunks = chunks
        self.materials = materials
        self.retriever = retriever
        self.clock = clock
        self.min_similarity = min_similarity

    # ---- use cases -------------------------------------------------------

    async def start(self, user_id: UUID, req: StudyStartRequest) -> StudySessionOut:
        """Builds the path from the roadmap and her standing on each topic,
        saves it (replacing an open session in the course) and begins reading."""
        roadmap = await self.roadmap.get_roadmap(user_id, req.course_id)  # checks membership
        if not roadmap.topics:
            raise Conflict(BUILDING) if roadmap.building else ValidationFailed(NO_TOPICS)
        by_id = {t.id: t for t in roadmap.topics}
        start, unmatched = None, False
        if req.topic_id is not None:
            if req.topic_id not in by_id:
                raise NotFound("Topic not found in this course")
            start = req.topic_id
        elif req.topic_hint:
            start = await self._resolve_topic(req.course_id, req.topic_hint, roadmap.topics)
            unmatched = start is None

        plan = build_study_path(
            [
                PathTopic(
                    t.id, t.name, t.page_from, t.page_to, tuple(t.prereqs), t.my.mastery, t.my.done
                )
                for t in roadmap.topics
            ],
            start=start,
            restudy=req.restudy,
        )
        if not plan.sections:
            raise ValidationFailed(ALL_MASTERED)
        why = explain_order(plan, {t.id: t.name for t in roadmap.topics})
        if unmatched:
            why = f"No topic here matched “{req.topic_hint}”. {why}"

        now = self.clock.now()
        await self.sessions.abandon_open(user_id, req.course_id, now)
        row = StudySession(
            user_id=user_id,
            course_id=req.course_id,
            topic_hint=req.topic_hint,
            state="reading",
            current_position=1,
            why_this_order=why,
            started_at=now,
        )
        sections = [
            StudySessionSection(
                position=position,
                topic_id=s.key,
                topic_name=by_id[s.key].name,
                part=s.part,
                parts=s.parts,
                material_id=by_id[s.key].material_id,
                page_from=s.page_from,
                page_to=s.page_to,
                status="reading" if position == 1 else "pending",
            )
            for position, s in enumerate(plan.sections, start=1)
        ]
        await self.sessions.create(row, sections)
        return await self._out(row, sections)

    async def get(self, user_id: UUID, session_id: UUID) -> StudySessionOut:
        return await self._out(await self._session(user_id, session_id))

    async def list_open(self, user_id: UUID) -> list[StudySessionBriefOut]:
        out = []
        for session in await self.sessions.list_open(user_id):
            sections = await self.sessions.sections(session.id)
            current = _current(session, sections)
            out.append(
                StudySessionBriefOut(
                    id=session.id,
                    course_id=session.course_id,
                    course_name=await self.sessions.course_name(session.course_id),
                    state=session.state,  # type: ignore[arg-type]
                    current_title=_title(current) if current else None,
                    sections_done=sum(1 for s in sections if s.status == "completed"),
                    sections_total=len(sections),
                    updated_at=session.updated_at,
                )
            )
        return out

    async def complete_section(
        self, user_id: UUID, session_id: UUID, section_id: UUID
    ) -> SectionCompleteOut:
        """For "I finished this section": its quiz, written for her level on the
        topic. Slides with no text to ask about complete the section at once."""
        session = await self._session(user_id, session_id)
        _ensure_open(session)
        if session.state == "quizzing":
            raise Conflict(QUIZ_FIRST)
        sections = await self.sessions.sections(session.id)
        current = _current(session, sections)
        if current is None or current.id != section_id:
            raise Conflict(NOT_CURRENT)

        chunks = await self.chunks.list_for_range(
            current.material_id, current.page_from, current.page_to
        )
        if not chunks:
            await self._complete(user_id, session, sections, current, score=None)
            return SectionCompleteOut(quiz=None, session=await self._out(session, sections))

        mastery = await self._topic_mastery(user_id, session.course_id, current)
        quiz = await self.quizzes.create_quiz(
            user_id,
            QuizCreate(
                material_ids=[current.material_id],
                page_from=current.page_from,
                page_to=current.page_to,
                counts=dict(SECTION_QUIZ),
            ),
            source="session",
            prefer_difficulty=preferred_difficulty(mastery),
        )
        current.status = "quizzing"
        current.quiz_id = quiz.id
        session.state = "quizzing"
        await self.sessions.flush()
        return SectionCompleteOut(quiz=quiz, session=await self._out(session, sections))

    async def advance(self, user_id: UUID, session_id: UUID) -> StudySessionOut:
        """After the section's quiz is finished: on to the next section, or the
        summary when the path is done."""
        session = await self._session(user_id, session_id)
        if session.state == "done":
            return await self._out(session)  # pressed twice: nothing more to do
        _ensure_open(session)
        if session.state == "reading":
            raise Conflict(READ_FIRST)
        sections = await self.sessions.sections(session.id)
        current = _current(session, sections)
        score = await self._finished_quiz_score(user_id, current)
        if current is None or score is None:
            raise Conflict(QUIZ_FIRST)
        await self._complete(user_id, session, sections, current, score=score)
        return await self._out(session, sections)

    async def end(self, user_id: UUID, session_id: UUID) -> SessionSummaryOut:
        """Stops here: the summary of what was done. A finished quiz on the
        current section still counts. Safe to call twice."""
        session = await self._session(user_id, session_id)
        if session.state == "done" and session.summary is not None:
            return SessionSummaryOut.model_validate(session.summary)
        _ensure_open(session)
        sections = await self.sessions.sections(session.id)
        current = _current(session, sections)
        if session.state == "quizzing" and current is not None:
            score = await self._finished_quiz_score(user_id, current)
            if score is not None:
                self._mark_completed(current, score)
                await self._mark_topic_done(user_id, sections, current)
        summary = self._finish(session, sections)
        await self.sessions.flush()
        return summary

    # ---- steps -------------------------------------------------------------

    async def _complete(
        self,
        user_id: UUID,
        session: StudySession,
        sections: list[StudySessionSection],
        current: StudySessionSection,
        score: float | None,
    ) -> None:
        self._mark_completed(current, score)
        await self._mark_topic_done(user_id, sections, current)
        upcoming = next(
            (s for s in sections if s.position > current.position and s.status != "completed"),
            None,
        )
        if upcoming is None:
            self._finish(session, sections)
        else:
            upcoming.status = "reading"
            session.current_position = upcoming.position
            session.state = "reading"
        await self.sessions.flush()

    def _mark_completed(self, section: StudySessionSection, score: float | None) -> None:
        section.status = "completed"
        section.score = score
        section.completed_at = self.clock.now()

    async def _mark_topic_done(
        self, user_id: UUID, sections: list[StudySessionSection], section: StudySessionSection
    ) -> None:
        """All of a topic's sections completed: the topic is done (spec §5.7)."""
        if section.topic_id is None:
            return
        same = [s for s in sections if s.topic_id == section.topic_id]
        if all(s.status == "completed" for s in same):
            await self.topics.set_done(user_id, section.topic_id, True, self.clock.now())

    def _finish(
        self, session: StudySession, sections: list[StudySessionSection]
    ) -> SessionSummaryOut:
        summary = _summary(session, sections)
        session.state = "done"
        session.ended_at = self.clock.now()
        session.summary = summary.model_dump(mode="json")
        return summary

    async def _finished_quiz_score(
        self, user_id: UUID, section: StudySessionSection | None
    ) -> float | None:
        """The section quiz's score once it is finished; None until then."""
        if section is None or section.quiz_id is None:
            return None
        quiz = await self.quiz_repo.get(section.quiz_id, user_id=user_id)
        if quiz is None or quiz.status != "finished":
            return None
        return quiz.score or 0.0

    async def _topic_mastery(
        self, user_id: UUID, course_id: UUID, section: StudySessionSection
    ) -> float | None:
        """Her average latest score on the topic's questions, as on the roadmap."""
        topic = await self.topics.get(section.topic_id) if section.topic_id else None
        material, low, high = (
            (topic.material_id, topic.page_from, topic.page_to)
            if topic
            else (section.material_id, section.page_from, section.page_to)
        )
        scores = [
            a.score
            for a in await self.attempts.latest_per_question(user_id, course_id)
            if a.material_id == material and a.page is not None and low <= a.page <= high
        ]
        return sum(scores) / len(scores) if scores else None

    async def _resolve_topic(
        self, course_id: UUID, hint: str, topics: list[TopicOut]
    ) -> UUID | None:
        """The topic she named: by its name first, else by searching the
        slides for her words and taking the topic of the best match."""
        wanted = _normalize(hint)
        for topic in topics:
            if _normalize(topic.name) == wanted:
                return topic.id
        for topic in topics:
            name = _normalize(topic.name)
            if wanted in name or (len(name) >= 4 and name in wanted):
                return topic.id
        if self.retriever is None:
            return None
        found = await self.retriever.retrieve(hint, [course_id], top_k=5)
        if not passes_gate(found, self.min_similarity):
            return None
        for hit in found.chunks:
            for topic in topics:
                if (
                    topic.material_id == hit.chunk.material_id
                    and topic.page_from <= hit.chunk.page_start <= topic.page_to
                ):
                    return topic.id
        return None

    async def _session(self, user_id: UUID, session_id: UUID) -> StudySession:
        session = await self.sessions.get(session_id, user_id)
        if session is None:
            raise NotFound("Study session not found")
        return session

    async def _out(
        self, session: StudySession, sections: list[StudySessionSection] | None = None
    ) -> StudySessionOut:
        if sections is None:
            sections = await self.sessions.sections(session.id)
        names = await self.materials.file_names({s.material_id for s in sections})
        items = [_section_out(s, names.get(s.material_id, "")) for s in sections]
        current = _current(session, sections)
        return StudySessionOut(
            id=session.id,
            course_id=session.course_id,
            course_name=await self.sessions.course_name(session.course_id),
            state=session.state,  # type: ignore[arg-type]
            why_this_order=session.why_this_order,
            current_position=session.current_position,
            sections=items,
            current_section=items[current.position - 1] if current else None,
            started_at=session.started_at,
            ended_at=session.ended_at,
            summary=SessionSummaryOut.model_validate(session.summary) if session.summary else None,
        )


def _current(
    session: StudySession, sections: list[StudySessionSection]
) -> StudySessionSection | None:
    """The section she is on, while the session is open."""
    if session.state not in OPEN_STATES:
        return None
    return next((s for s in sections if s.position == session.current_position), None)


def _ensure_open(session: StudySession) -> None:
    if session.state == "abandoned":
        raise Conflict(REPLACED)
    if session.state not in OPEN_STATES:
        raise Conflict(ENDED)


def _title(section: StudySessionSection) -> str:
    return section_title(section.topic_name, section.part, section.parts)


def _section_out(section: StudySessionSection, file_name: str) -> StudySectionOut:
    return StudySectionOut(
        id=section.id,
        position=section.position,
        title=_title(section),
        topic_id=section.topic_id,
        topic_name=section.topic_name,
        material_id=section.material_id,
        file_name=file_name,
        page_from=section.page_from,
        page_to=section.page_to,
        status=section.status,  # type: ignore[arg-type]
        quiz_id=section.quiz_id,
        score=section.score,
    )


def _summary(session: StudySession, sections: list[StudySessionSection]) -> SessionSummaryOut:
    def key(s: StudySessionSection) -> object:
        return s.topic_id or s.topic_name

    names = {key(s): s.topic_name for s in sections}
    totals = session_totals(
        [SectionResult(key(s), s.status == "completed", s.score) for s in sections], names
    )
    upcoming = next((s for s in sections if s.status != "completed"), None)
    return SessionSummaryOut(
        sections_done=totals.sections_done,
        sections_total=len(sections),
        avg_score=totals.avg_score,
        minutes=round(session.active_seconds / 60),
        weak_topics=totals.weak_topics,
        next_steps=next_steps(totals, _title(upcoming) if upcoming else None),
    )


def _normalize(text: str) -> str:
    """For matching a typed topic to a name: case, accents, Arabic letter
    forms and punctuation don't matter."""
    text = unicodedata.normalize("NFKD", text.lower().replace("ـ", ""))
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub("[إأآ]", "ا", text).replace("ة", "ه").replace("ى", "ي")
    return " ".join(re.sub(r"[^\w\s]", " ", text).split())
