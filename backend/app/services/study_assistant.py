"""Study Partner Mode from the course chat. "Where do I start?" starts a
study session and replies with the path and why; "I finished" starts the quiz
of the section she is reading. The replies are written by code, not the AI:
the path, the order and the reason come from the session engine.

Anything else returns None, and the message goes on to the planner or the
tutor."""

from uuid import UUID

from app.core.errors import AppError
from app.core.types import CurrentUser
from app.domain.path_planner import isolate
from app.domain.study_intent import finished_section, normalize, study_request
from app.repositories.course_repo import CourseRepository
from app.schemas.chat import ChatActionOut
from app.schemas.study import StudySectionOut, StudySessionOut, StudyStartRequest
from app.services.planner_assistant import PlannerReply
from app.services.study_session_service import StudySessionService
from app.services.usage_service import UsageService

LISTED = 8  # sections listed in the reply; the session page shows them all


class StudyAssistant:
    def __init__(
        self, sessions: StudySessionService, courses: CourseRepository, usage: UsageService
    ):
        self.sessions = sessions
        self.courses = courses
        self.usage = usage

    async def reply(self, user: CurrentUser, course_id: UUID, message: str) -> PlannerReply | None:
        if finished_section(message):
            session = await self._open_session(user.id, course_id)
            if session is None:  # nothing to finish here: the tutor answers
                return None
            return await self._finish(user, session)
        request = study_request(message)
        if request is None:
            return None
        hint = request.hint
        if hint and await self._names_the_course(course_id, hint):
            hint = None  # "I'm studying Databases" in Databases: the whole course
        if hint is None:
            open_session = await self._open_session(user.id, course_id)
            if open_session is not None:
                return _continue(open_session)
        try:
            session = await self.sessions.start(
                user.id, StudyStartRequest(course_id=course_id, topic_hint=hint)
            )
        except AppError as error:  # still building, no topics, all known
            return PlannerReply(text=error.message)
        return _started(session)

    async def _finish(self, user: CurrentUser, session: StudySessionOut) -> PlannerReply:
        current = session.current_section
        assert current is not None  # an open session is on a section
        if session.state == "quizzing":
            return PlannerReply(
                text=(
                    f"Your quiz on **{isolate(current.title)}** is waiting. Answer it, then go on."
                ),
                actions=[_open(session, "Open the quiz")],
            )
        try:
            await self.usage.ensure_can_quiz(user)  # a section quiz is a quiz
            done = await self.sessions.complete_section(user.id, session.id, current.id)
        except AppError as error:
            return PlannerReply(text=error.message)
        if done.quiz is None:  # slides with nothing to ask about
            nxt = done.session.current_section
            text = f"Done with **{isolate(current.title)}**." + (
                f" Next: **{isolate(nxt.title)}**." if nxt else " That was the last section."
            )
            return PlannerReply(text=text, actions=[_open(done.session, "Open the session")])
        count = len(done.quiz.items)
        return PlannerReply(
            text=(
                f"Nice. Your quiz on **{isolate(current.title)}** is ready: "
                f"{count} short questions. You see how you did at the end."
            ),
            actions=[_open(done.session, "Open the quiz")],
        )

    async def _open_session(self, user_id: UUID, course_id: UUID) -> StudySessionOut | None:
        for brief in await self.sessions.list_open(user_id):
            if brief.course_id == course_id:
                return await self.sessions.get(user_id, brief.id)
        return None

    async def _names_the_course(self, course_id: UUID, hint: str) -> bool:
        course = await self.courses.get(course_id)
        if course is None:
            return False
        wanted = normalize(hint)
        return any(
            wanted == name or (len(wanted) >= 4 and wanted in name)
            for name in (normalize(course.name), normalize(course.code or ""))
            if name
        )


def _started(session: StudySessionOut) -> PlannerReply:
    sections = session.sections
    lines = [
        f"{s.position}. [{isolate(s.title)}]({_slides_link(s)}) · {_slides(s.page_from, s.page_to)}"
        for s in sections[:LISTED]
    ]
    if len(sections) > LISTED:
        lines.append(f"…and {len(sections) - LISTED} more in the session.")
    text = "\n".join(
        [
            f"Here’s your study path through {isolate(session.course_name)}, "
            f"{len(sections)} section{'s' if len(sections) != 1 else ''}:",
            "",
            *lines,
            "",
            session.why_this_order,
            "",
            "Read the first section, then press “I finished this section” "
            "(or tell me here) for a short quiz.",
        ]
    )
    return PlannerReply(text=text, actions=[_open(session, "Start the session")])


def _continue(session: StudySessionOut) -> PlannerReply:
    done = sum(1 for s in session.sections if s.status == "completed")
    current = session.current_section
    where = f" You’re on **{isolate(current.title)}**" if current else ""
    return PlannerReply(
        text=(
            f"You already have a study session open in this course.{where} "
            f"({done} of {len(session.sections)} sections done). "
            "To start from another topic, name it, or use Study on the roadmap."
        ),
        actions=[_open(session, "Continue studying")],
    )


def _open(session: StudySessionOut, title: str) -> ChatActionOut:
    return ChatActionOut(kind="study", id=session.id, title=title, when=None, reminder=False)


def _slides_link(section: StudySectionOut) -> str:
    return f"/materials/{section.material_id}?page={section.page_from}&to={section.page_to}"


def _slides(first: int, last: int) -> str:
    return f"slide {first}" if first == last else f"slides {first}–{last}"
