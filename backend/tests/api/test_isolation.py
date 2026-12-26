"""Privacy between students (spec F18, plan M6 "isolation tests").

The owner makes one of everything: a course with slides, a chat, a quiz, an
exam, flashcards, notes, events, tasks, reminders, a notification, a study
plan, a study session, a group chat summary and an old exam. Then two other
students try every request that names one of her things:

- a classmate, a member of her course: they share the slides and the roadmap,
  nothing personal, and only the class admin may change the course (403);
- a stranger outside the course, who must not even learn that it exists (404).

Refused requests change nothing at all: the whole database is compared before
and after them. A few requests may succeed (a search, "mark these done"), but
show and change nothing of hers. A guard lists every id a request can carry, in
the path, the query or the body, and fails when one isn't tried here: a new
route can't skip this file.
"""

import json
import re
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import text

from app.api.deps import get_clock
from app.core.clock import FrozenClock
from app.core.config import get_settings
from app.core.security import JWTVerifier
from app.jobs.reminders import send_due_reminders
from app.main import create_app
from app.repositories.allowed_user_repo import AllowedUserRepository
from app.repositories.course_repo import CourseRepository
from tests.api.helpers import create_course, upload
from tests.api.test_auth import bearer
from tests.api.test_past_papers import FINAL
from tests.api.test_planner import START, iso
from tests.api.test_plans import WEEK
from tests.api.test_roadmap import SLIDES
from tests.api.test_summaries import CHAT
from tests.factories.files import make_pdf, words
from tests.fakes.tokens import SUPABASE_URL, StaticJWKClient, make_token

OWNER, CLASSMATE, STRANGER = "owner@uni.edu", "classmate@uni.edu", "stranger@uni.edu"
MARK = "owner-only"  # in everything the owner writes herself; never in their replies
NETWORKS = [
    (t, f"{t} move packets between hosts. " + words(40, t.lower()))
    for t in ("Routers", "Switches", "Subnets", "Firewalls", "Sockets", "Protocols")
]
EXAM_DAY = str((START + timedelta(days=21)).date())

# Ids of her things only she may see (shared ones: course, material, topics).
PERSONAL = (
    "thread", "quiz", "quiz_item", "exam", "exam_item", "card", "draft_card", "review_item",
    "event", "task", "reminder", "notification", "plan", "plan_item", "session", "section",
    "import", "summary_item", "paper",
)  # fmt: skip
SHARED = ("course", "material", "topic", "topic2")


class Student:
    """One student's requests, always with her own sign-in."""

    def __init__(self, client: AsyncClient, email: str):
        self.client, self.email, self.id = client, email, uuid.uuid4()
        self.headers = bearer(make_token(email=email, sub=str(self.id)))

    async def request(self, method: str, url: str, **kw) -> Response:
        return await self.client.request(method, url, headers=self.headers, **kw)

    async def get(self, url: str, **kw) -> Response:
        return await self.request("GET", url, **kw)

    async def post(self, url: str, **kw) -> Response:
        return await self.request("POST", url, **kw)

    async def ok(self, method: str, url: str, **kw) -> Any:
        response = await self.request(method, url, **kw)
        assert response.status_code < 300, f"{method} {url}: {response.text}"
        return response.json() if response.content else None


@dataclass
class School:
    app: Any
    clock: FrozenClock
    owner: Student
    classmate: Student
    stranger: Student
    worlds: dict[str, dict[str, str]] = field(default_factory=dict)

    async def rows(self) -> dict[str, list[dict]]:
        """Every row of every table: the whole state of the database."""
        async with self.app.state.session_factory() as db:
            tables = (
                await db.execute(
                    text(
                        "SELECT tablename FROM pg_tables WHERE schemaname = 'public' "
                        "AND tablename <> 'alembic_version' ORDER BY tablename"
                    )
                )
            ).scalars()
            state = {}
            for table in list(tables):
                found = await db.execute(text(f'SELECT to_jsonb(t)::text FROM "{table}" t'))
                state[table] = sorted((json.loads(r) for r in found.scalars()), key=json.dumps)
            return state


@pytest.fixture
async def school(settings, _migrated):
    secured = settings.model_copy(
        update={"auth_mode": "supabase", "supabase_url": SUPABASE_URL, "admin_emails": ""}
    )
    app = create_app(secured)
    clock = FrozenClock(START)  # Tue 1 Dec 2026, 12:00 in Cairo: the group chat's days
    app.dependency_overrides[get_settings] = lambda: secured
    app.dependency_overrides[get_clock] = lambda: clock
    async with app.router.lifespan_context(app):
        app.state.jwt_verifier = JWTVerifier(SUPABASE_URL, jwk_client=StaticJWKClient())
        async with app.state.session_factory() as db:
            for email in (OWNER, CLASSMATE, STRANGER):
                await AllowedUserRepository(db).add(email, added_by=None)
            await db.commit()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            people = [Student(c, email) for email in (OWNER, CLASSMATE, STRANGER)]
            here = School(app, clock, *people)
            here.worlds = {
                "owner": await _owners_world(here),
                "stranger": await _strangers_world(here.stranger),
            }
            await here.classmate.ok("GET", "/api/v1/me")  # her profile, before she joins
            async with app.state.session_factory() as db:
                course = uuid.UUID(here.worlds["owner"]["course"])
                await CourseRepository(db).add_member(course, here.classmate.id, role="student")
                await db.commit()
            yield here


async def _owners_world(school: School) -> dict[str, str]:
    owner, w = school.owner, {}
    w["course"] = await create_course(owner, "Data Structures")
    uploaded = await upload(owner, w["course"], "Lecture5.pdf", make_pdf(SLIDES))
    assert uploaded.status_code in (201, 202), uploaded.text
    w["material"] = uploaded.json()["material_id"]
    topics = (await owner.ok("GET", f"/api/v1/courses/{w['course']}/roadmap"))["topics"]
    w["topic"], w["topic2"] = topics[0]["id"], topics[1]["id"]
    await owner.ok("POST", f"/api/v1/topics/{w['topic']}/complete", json={"completed": True})

    thread = await owner.ok("POST", "/api/v1/chat/threads", json={"course_id": w["course"]})
    w["thread"] = thread["id"]
    question = {"content": f"{MARK}: what are arrays?"}
    await owner.ok("POST", f"/api/v1/chat/threads/{w['thread']}/messages", json=question)

    quiz = await owner.ok("POST", "/api/v1/quizzes", json={"material_id": w["material"]})
    w["quiz"], w["quiz_item"] = quiz["id"], quiz["items"][1]["id"]
    first = {"quiz_item_id": quiz["items"][0]["id"], "answer_text": f"{MARK} answer"}
    await owner.ok("POST", f"/api/v1/quizzes/{w['quiz']}/answers", json=first)

    url = f"/api/v1/materials/{w['material']}/flashcards/draft"
    ranges = {"ranges": [{"page_from": 1, "page_to": 3}]}
    w["card"] = (await owner.ok("POST", url, json=ranges))["cards"][0]["id"]
    await owner.ok("POST", "/api/v1/flashcards/keep", json={"card_ids": [w["card"]]})
    ranges = {"ranges": [{"page_from": 4, "page_to": 5}]}  # kept drafts go; these stay
    w["draft_card"] = (await owner.ok("POST", url, json=ranges))["cards"][0]["id"]
    w["review_item"] = (await owner.ok("GET", "/api/v1/review/due"))["items"][0]["id"]

    sticky = {"x": 0.5, "y": 0.5, "text": f"{MARK} note", "color": "#2563eb"}
    note = {"strokes": [], "notes": [sticky]}
    await owner.ok("PUT", f"/api/v1/materials/{w['material']}/notes/2", json=note)

    event = await owner.ok(
        "POST",
        "/api/v1/events",
        json={
            "title": f"{MARK} quiz 2",
            "type": "quiz",
            "starts_at": iso(START + timedelta(days=2)),
            "course_id": w["course"],
            "reminders": [{"before_minutes": 24 * 60}],
        },
    )
    w["event"], w["reminder"] = event["id"], event["reminders"][0]["id"]
    task = await owner.ok(
        "POST",
        "/api/v1/tasks",
        json={
            "title": f"{MARK} lab report",
            "due_at": iso(START + timedelta(days=3)),
            "course_id": w["course"],
            "reminders": [{"at": iso(START + timedelta(minutes=30))}],
        },
    )
    w["task"] = task["id"]
    school.clock.advance(timedelta(hours=1))
    assert await send_due_reminders(school.app, school.clock) == 1
    w["notification"] = (await owner.ok("GET", "/api/v1/notifications"))[0]["id"]

    body = {"course_id": w["course"], "minutes_by_weekday": WEEK, "exam_date": EXAM_DAY}
    plan = await owner.ok("POST", "/api/v1/study-plans", json=body)
    w["plan"] = plan["id"]
    w["plan_item"] = next(i for day in plan["days"] for i in day["items"])["id"]

    body = {"course_id": w["course"], "restudy": False}
    session = await owner.ok("POST", "/api/v1/study-sessions", json=body)
    w["session"], w["section"] = session["id"], session["current_section"]["id"]

    w["import"] = (await owner.ok("POST", "/api/v1/chat-imports", data={"text": CHAT}))["id"]
    summary = await owner.ok("POST", "/api/v1/summaries", json={"days": 2})
    w["summary_item"] = summary["items"][0]["id"]

    paper = ("files", ("final.pdf", FINAL, "application/pdf"))
    url = f"/api/v1/courses/{w['course']}/past-papers"
    w["paper"] = (await owner.ok("POST", url, files=[paper]))["id"]

    # Last: a running exam closes her tutor and quizzes in this course.
    body = {"course_id": w["course"], "duration_minutes": 30, "counts": {"mcq": 5}}
    exam = await owner.ok("POST", "/api/v1/exams", json=body)
    w["exam"], w["exam_item"] = exam["id"], exam["items"][0]["id"]
    return w


async def _strangers_world(stranger: Student) -> dict[str, str]:
    """Her own course and things, to send the owner's ids inside her own requests."""
    s = {"course": await create_course(stranger, "Networks")}
    uploaded = await upload(stranger, s["course"], "Intro.pdf", make_pdf(NETWORKS))
    s["material"] = uploaded.json()["material_id"]
    topics = (await stranger.ok("GET", f"/api/v1/courses/{s['course']}/roadmap"))["topics"]
    s["topic"] = topics[0]["id"]
    s["quiz"] = (await stranger.ok("POST", "/api/v1/quizzes", json={"material_id": s["material"]}))[
        "id"
    ]
    thread = await stranger.ok("POST", "/api/v1/chat/threads", json={"course_id": s["course"]})
    s["thread"] = thread["id"]
    body = {"title": "Dentist", "type": "other", "starts_at": iso(START + timedelta(days=5))}
    s["event"] = (await stranger.ok("POST", "/api/v1/events", json=body))["id"]
    s["task"] = (await stranger.ok("POST", "/api/v1/tasks", json={"title": "Groceries"}))["id"]
    return s


# ---- what each request names ------------------------------------------------


@dataclass(frozen=True)
class Id:
    """An id from a world: the owner's, unless it says the stranger's."""

    key: str
    whose: str = "owner"


def theirs(key: str) -> Id:
    return Id(key, "stranger")


ROUTE_IDS = {
    "course_id": Id("course"), "material_id": Id("material"), "topic_id": Id("topic"),
    "thread_id": Id("thread"), "quiz_id": Id("quiz"), "exam_id": Id("exam"),
    "card_id": Id("card"), "event_id": Id("event"), "task_id": Id("task"),
    "reminder_id": Id("reminder"), "notification_id": Id("notification"),
    "plan_id": Id("plan"), "session_id": Id("session"), "section_id": Id("section"),
    "import_id": Id("import"), "paper_id": Id("paper"), "page": 2, "email": OWNER,
}  # fmt: skip
PDF = make_pdf([("Taken over", "Slides that should never get in.")])
NO = frozenset({404})
ADMIN_ONLY = frozenset({403})


@dataclass
class Try:
    """One request, sent by the classmate and by the stranger. Expected
    statuses for each (None: not sent by her, as it's hers to do)."""

    method: str
    route: str
    path: dict[str, Any] = field(default_factory=dict)  # route ids other than ROUTE_IDS
    query: dict[str, Any] | None = None
    body: dict[str, Any] | None = None
    upload: str | None = None  # "file" (slides) or "files" (an old exam)
    classmate: frozenset[int] | None = NO
    stranger: frozenset[int] | None = NO
    check: Callable[[School, Response], Awaitable[None]] | None = None  # after each

    def url(self, worlds) -> str:
        names = re.findall(r"{(\w+)}", self.route)
        filled = {n: _resolve(self.path.get(n, ROUTE_IDS.get(n)), worlds) for n in names}
        return self.route.format(**filled)

    def kwargs(self, worlds) -> dict:
        kw: dict[str, Any] = {}
        if self.query is not None:
            kw["params"] = _resolve(self.query, worlds)
        if self.body is not None:
            kw["json"] = _resolve(self.body, worlds)
        if self.upload == "file":
            kw["files"] = {"file": ("taken.pdf", PDF, "application/pdf")}
        elif self.upload == "files":
            kw["files"] = [("files", ("taken.pdf", PDF, "application/pdf"))]
        return kw

    def covers(self) -> set[tuple[str, str, str]]:
        """The ids this request carries: (method, route, "where:name")."""
        found = {f"path:{name}" for name in re.findall(r"{(\w+)}", self.route)}
        for where, values in (("query", self.query), ("body", self.body)):
            found |= {f"{where}:{k}" for k, v in (values or {}).items() if _names_an_id(v)}
        return {(self.method, self.route, where) for where in found}


def _resolve(value, worlds):
    if isinstance(value, Id):
        return worlds[value.whose][value.key]
    if isinstance(value, list):
        return [_resolve(v, worlds) for v in value]
    if isinstance(value, dict):
        return {k: _resolve(v, worlds) for k, v in value.items()}
    return value


def _names_an_id(value) -> bool:
    if isinstance(value, list):
        return any(_names_an_id(v) for v in value)
    return isinstance(value, Id)


def _exam(**body) -> dict:
    return {"duration_minutes": 30, "counts": {"mcq": 5}, **body}


def _event(**body) -> dict:
    return {"title": "Mine", "type": "other", "starts_at": iso(START + timedelta(days=4)), **body}


V1 = "/api/v1"
MEMBER_READS = None  # hers too: a member reads the course's slides (tried below)

REFUSED = [
    # Her chat, quizzes and exam.
    Try("GET", f"{V1}/chat/threads/{{thread_id}}/messages"),
    Try("POST", f"{V1}/chat/threads/{{thread_id}}/messages", body={"content": "hi"}),
    Try("POST", f"{V1}/chat/threads/{{thread_id}}/messages/stream", body={"content": "hi"}),
    Try("DELETE", f"{V1}/chat/threads/{{thread_id}}"),
    Try("GET", f"{V1}/quizzes/{{quiz_id}}"),
    Try(
        "POST",
        f"{V1}/quizzes/{{quiz_id}}/answers",
        body={"quiz_item_id": Id("quiz_item"), "answer_text": "mine"},
    ),
    Try("POST", f"{V1}/quizzes/{{quiz_id}}/finish"),
    Try("POST", f"{V1}/quizzes/{{quiz_id}}/time", body={"minutes": 5}),
    Try("GET", f"{V1}/exams/{{exam_id}}"),
    Try(
        "PUT",
        f"{V1}/exams/{{exam_id}}/items/{{item_id}}",
        path={"item_id": Id("exam_item")},
        body={"selected_index": 0},
    ),
    Try("POST", f"{V1}/exams/{{exam_id}}/submit"),
    # Her flashcards and reviews.
    Try("PATCH", f"{V1}/flashcards/{{card_id}}", body={"front": "Mine", "back": "Now"}),
    Try("DELETE", f"{V1}/flashcards/{{card_id}}"),
    Try(
        "POST",
        f"{V1}/review/{{item_id}}/answer",
        path={"item_id": Id("review_item")},
        body={"rating": "good"},
    ),
    # Her planner.
    Try("PATCH", f"{V1}/events/{{event_id}}", body={"title": "Mine now"}),
    Try("POST", f"{V1}/events/{{event_id}}/done", body={"done": True}),
    Try("DELETE", f"{V1}/events/{{event_id}}"),
    Try("PATCH", f"{V1}/tasks/{{task_id}}", body={"title": "Mine now"}),
    Try("DELETE", f"{V1}/tasks/{{task_id}}"),
    Try("DELETE", f"{V1}/reminders/{{reminder_id}}"),
    Try("POST", f"{V1}/reminders", body={"task_id": Id("task"), "before_minutes": 60}),
    Try("POST", f"{V1}/reminders", body={"event_id": Id("event"), "before_minutes": 60}),
    Try("POST", f"{V1}/notifications/{{notification_id}}/read"),
    # Her study plan and study session.
    Try(
        "PATCH",
        f"{V1}/study-plans/items/{{item_id}}",
        path={"item_id": Id("plan_item")},
        body={"done": True},
    ),
    Try("POST", f"{V1}/study-plans/{{plan_id}}/regenerate", body={}),
    Try("DELETE", f"{V1}/study-plans/{{plan_id}}"),
    Try(
        "POST",
        f"{V1}/study-plans",
        body={"course_id": Id("course"), "minutes_by_weekday": WEEK, "exam_event_id": Id("event")},
        classmate=frozenset({404, 422}),
        stranger=None,
    ),
    Try("GET", f"{V1}/study-sessions/{{session_id}}"),
    Try("POST", f"{V1}/study-sessions/{{session_id}}/sections/{{section_id}}/complete"),
    Try("POST", f"{V1}/study-sessions/{{session_id}}/advance"),
    Try("POST", f"{V1}/study-sessions/{{session_id}}/end"),
    # Her group chat and its summary.
    Try("DELETE", f"{V1}/chat-imports/{{import_id}}"),
    *(
        Try("POST", f"{V1}/summary-items/{{item_id}}/{verb}", path={"item_id": Id("summary_item")})
        for verb in ("accept", "dismiss", "restore")
    ),
    # Her old exam.
    Try("GET", f"{V1}/past-papers/{{paper_id}}"),
    Try("POST", f"{V1}/past-papers/{{paper_id}}/exams", body={"duration_minutes": 30}),
    Try("POST", f"{V1}/past-papers/{{paper_id}}/retry"),
    Try("DELETE", f"{V1}/past-papers/{{paper_id}}"),
    # The course: a member reads it, only its admin changes it.
    Try("GET", f"{V1}/courses/{{course_id}}", classmate=MEMBER_READS),
    Try("GET", f"{V1}/courses/{{course_id}}/materials", classmate=MEMBER_READS),
    Try("GET", f"{V1}/courses/{{course_id}}/roadmap", classmate=MEMBER_READS),
    Try("GET", f"{V1}/courses/{{course_id}}/progress", classmate=MEMBER_READS),
    Try("GET", f"{V1}/courses/{{course_id}}/past-papers", classmate=MEMBER_READS),
    Try("POST", f"{V1}/courses/{{course_id}}/past-papers", upload="files", classmate=MEMBER_READS),
    Try("GET", f"{V1}/materials/{{material_id}}/file", classmate=MEMBER_READS),
    Try("GET", f"{V1}/materials/{{material_id}}/view", classmate=MEMBER_READS),
    Try("GET", f"{V1}/materials/{{material_id}}/pages/{{page}}", classmate=MEMBER_READS),
    Try("GET", f"{V1}/materials/{{material_id}}/status", classmate=MEMBER_READS),
    Try("GET", f"{V1}/materials/{{material_id}}/notes", classmate=MEMBER_READS),
    Try(
        "PUT",
        f"{V1}/materials/{{material_id}}/notes/{{page}}",
        body={"strokes": [], "notes": []},
        classmate=MEMBER_READS,
    ),
    Try(
        "POST",
        f"{V1}/materials/{{material_id}}/flashcards/draft",
        body={"ranges": [{"page_from": 1, "page_to": 1}]},
        classmate=MEMBER_READS,
    ),
    Try(
        "POST",
        f"{V1}/topics/{{topic_id}}/complete",
        body={"completed": True},
        classmate=MEMBER_READS,
    ),
    Try("PATCH", f"{V1}/courses/{{course_id}}", body={"name": "Taken over"}, classmate=ADMIN_ONLY),
    Try("DELETE", f"{V1}/courses/{{course_id}}", classmate=ADMIN_ONLY),
    Try("POST", f"{V1}/courses/{{course_id}}/materials", upload="file", classmate=ADMIN_ONLY),
    Try(
        "POST",
        f"{V1}/courses/{{course_id}}/roadmap/generate",
        body={"material_ids": [Id("material")]},
        classmate=ADMIN_ONLY,
    ),
    Try(
        "PUT",
        f"{V1}/courses/{{course_id}}/roadmap/order",
        body={"topic_ids": [Id("topic2"), Id("topic")]},
        classmate=ADMIN_ONLY,
    ),
    Try("DELETE", f"{V1}/materials/{{material_id}}", classmate=ADMIN_ONLY),
    Try("POST", f"{V1}/materials/{{material_id}}/retry", classmate=ADMIN_ONLY),
    Try("PATCH", f"{V1}/topics/{{topic_id}}", body={"name": "Renamed"}, classmate=ADMIN_ONLY),
    Try("DELETE", f"{V1}/topics/{{topic_id}}", classmate=ADMIN_ONLY),
    Try(
        "POST",
        f"{V1}/topics/{{topic_id}}/merge",
        body={"with_topic_id": Id("topic2")},
        classmate=ADMIN_ONLY,
    ),
    Try(
        "POST",
        f"{V1}/topics/{{topic_id}}/split",
        body={"at_page": 2, "name": "Half"},
        classmate=ADMIN_ONLY,
    ),
    # Her course named in the stranger's requests.
    Try("GET", f"{V1}/chat/threads", query={"course_id": Id("course")}, classmate=MEMBER_READS),
    Try("POST", f"{V1}/chat/threads", body={"course_id": Id("course")}, classmate=MEMBER_READS),
    # Only the site admin may use /ask (everyone else asks in the chat): refused
    # before any id is read, so it says nothing about her course or her file.
    *(
        Try("POST", f"{V1}/ask", body=body, classmate=ADMIN_ONLY, stranger=ADMIN_ONLY)
        for body in (
            {"course_id": Id("course"), "question": "Arrays?"},
            {"material_id": Id("material"), "question": "Arrays?"},
        )
    ),
    Try(
        "POST",
        f"{V1}/search",
        body={"course_id": Id("course"), "query": "arrays"},
        classmate=MEMBER_READS,
    ),
    Try("POST", f"{V1}/quizzes", body={"material_id": Id("material")}, classmate=MEMBER_READS),
    Try("POST", f"{V1}/quizzes", body={"material_ids": [Id("material")]}, classmate=MEMBER_READS),
    Try("POST", f"{V1}/quizzes/review", body={"course_id": Id("course")}, classmate=MEMBER_READS),
    Try("POST", f"{V1}/exams", body=_exam(course_id=Id("course")), classmate=MEMBER_READS),
    Try("GET", f"{V1}/exams", query={"course_id": Id("course")}, classmate=MEMBER_READS),
    Try("POST", f"{V1}/events", body=_event(course_id=Id("course")), classmate=MEMBER_READS),
    Try(
        "POST",
        f"{V1}/tasks",
        body={"title": "Mine", "course_id": Id("course")},
        classmate=MEMBER_READS,
    ),
    Try(
        "POST",
        f"{V1}/study-plans",
        body={"course_id": Id("course"), "minutes_by_weekday": WEEK, "exam_date": EXAM_DAY},
        classmate=MEMBER_READS,
    ),
    Try(
        "GET", f"{V1}/study-plans/active", query={"course_id": Id("course")}, classmate=MEMBER_READS
    ),
    Try(
        "POST",
        f"{V1}/study-sessions",
        body={"course_id": Id("course"), "restudy": False},
        classmate=MEMBER_READS,
    ),
    Try(
        "POST",
        f"{V1}/stats/heartbeat",
        body={"course_id": Id("course"), "active_seconds": 30},
        classmate=MEMBER_READS,
    ),
    *(
        Try("GET", f"{V1}/stats/{name}", query={"course_id": Id("course")}, classmate=MEMBER_READS)
        for name in ("overview", "activity", "weak-topics")
    ),
    # Her things named inside the stranger's own requests.
    *(
        Try(
            "POST",
            f"{V1}/exams",
            body=_exam(course_id=theirs("course"), **extra),
            classmate=None,
            stranger=frozenset({404, 422}),
        )
        for extra in ({"material_ids": [Id("material")]}, {"topic_ids": [Id("topic")]})
    ),
    Try(
        "POST",
        f"{V1}/quizzes/{{quiz_id}}/answers",
        path={"quiz_id": theirs("quiz")},
        body={"quiz_item_id": Id("quiz_item"), "answer_text": "mine"},
        classmate=None,
        stranger=frozenset({404, 422}),
    ),
    Try(
        "PATCH",
        f"{V1}/events/{{event_id}}",
        path={"event_id": theirs("event")},
        body={"course_id": Id("course")},
        classmate=None,
    ),
    Try(
        "PATCH",
        f"{V1}/tasks/{{task_id}}",
        path={"task_id": theirs("task")},
        body={"course_id": Id("course")},
        classmate=None,
    ),
    Try(
        "POST",
        f"{V1}/study-plans",
        body={
            "course_id": theirs("course"),
            "minutes_by_weekday": WEEK,
            "exam_event_id": Id("event"),
        },
        classmate=None,
        stranger=frozenset({404, 422}),
    ),
    Try(
        "POST",
        f"{V1}/study-sessions",
        body={"course_id": theirs("course"), "topic_id": Id("topic"), "restudy": False},
        classmate=None,
        stranger=frozenset({404, 422}),
    ),
    Try(
        "PUT",
        f"{V1}/courses/{{course_id}}/roadmap/order",
        path={"course_id": theirs("course")},
        body={"topic_ids": [theirs("topic"), Id("topic")]},
        classmate=None,
        stranger=frozenset({404, 422}),
    ),
    Try(
        "POST",
        f"{V1}/courses/{{course_id}}/roadmap/generate",
        path={"course_id": theirs("course")},
        body={"material_ids": [Id("material")]},
        classmate=None,
        stranger=frozenset({404, 422}),
    ),
    Try(
        "POST",
        f"{V1}/topics/{{topic_id}}/merge",
        path={"topic_id": theirs("topic")},
        body={"with_topic_id": Id("topic")},
        classmate=None,
        stranger=frozenset({404, 422}),
    ),
    # The site admin's pages (who used the AI how much, too).
    Try("GET", f"{V1}/admin/usage", classmate=ADMIN_ONLY, stranger=ADMIN_ONLY),
    Try("DELETE", f"{V1}/admin/users/{{email}}", classmate=ADMIN_ONLY, stranger=ADMIN_ONLY),
    Try(
        "POST",
        f"{V1}/admin/users/{{email}}/reset-password",
        classmate=ADMIN_ONLY,
        stranger=ADMIN_ONLY,
    ),
]


# ---- requests that may succeed, and still don't touch her things -------------


async def _rows_of(school: School, table: str, **match) -> list[dict]:
    return [r for r in (await school.rows())[table] if all(r[k] == v for k, v in match.items())]


async def _her_task_open(school: School, _response: Response) -> None:
    task_id = school.worlds["owner"]["task"]
    [task] = await _rows_of(school, "tasks", id=task_id)
    assert task["done_at"] is None


async def _her_card_a_draft(school: School, _response: Response) -> None:
    [card] = await _rows_of(school, "flashcards", id=school.worlds["owner"]["draft_card"])
    assert card["status"] == "draft"


async def _her_session_time_unchanged(school: School, _response: Response) -> None:
    [session] = await _rows_of(school, "study_sessions", id=school.worlds["owner"]["session"])
    assert session["active_seconds"] == 0


SAME_ANSWER = frozenset({200, 201, 204, 404})

HARMLESS = [
    # Her file named in the stranger's search and chat: nothing found.
    Try(
        "POST",
        f"{V1}/search",
        body={"material_id": Id("material"), "query": "arrays core structure"},
        classmate=None,
        stranger=frozenset({200}),
    ),
    *(
        Try(
            "POST",
            f"{V1}/chat/threads/{{thread_id}}/messages{tail}",
            path={"thread_id": theirs("thread")},
            body={"content": "What are arrays?", "material_id": Id("material")},
            classmate=None,
            stranger=frozenset({200, 201}),
        )
        for tail in ("", "/stream")
    ),
    # Her ids in "mark these done" and "keep these cards": nothing happens to hers.
    Try(
        "POST",
        f"{V1}/tasks/done",
        body={"ids": [Id("task")], "done": True},
        classmate=SAME_ANSWER,
        stranger=SAME_ANSWER,
        check=_her_task_open,
    ),
    Try(
        "POST",
        f"{V1}/flashcards/keep",
        body={"card_ids": [Id("draft_card")]},
        classmate=SAME_ANSWER,
        stranger=SAME_ANSWER,
        check=_her_card_a_draft,
    ),
    # Her session's id in their heartbeats: the time is theirs, not her session's.
    Try(
        "POST",
        f"{V1}/stats/heartbeat",
        body={"active_seconds": 30, "study_session_id": Id("session")},
        classmate=SAME_ANSWER,
        stranger=SAME_ANSWER,
        check=_her_session_time_unchanged,
    ),
    # Her course or file as a filter on their own lists: theirs only (none).
    *(
        Try(
            "GET",
            f"{V1}/{name}",
            query={"course_id": Id("course")},
            classmate=None,
            stranger=frozenset({200, 404}),
        )
        for name in ("events", "tasks")
    ),
    Try(
        "GET",
        f"{V1}/flashcards",
        query={"material_id": Id("material")},
        classmate=frozenset({200}),
        stranger=frozenset({200, 404}),
    ),
]


# ---- the tests ---------------------------------------------------------------


async def _send_all(school: School, attempts: list[Try]) -> list[str]:
    """Sends each request as the classmate and as the stranger; returns what
    went wrong, all of it, so one run shows every problem."""
    problems = []
    for attempt in attempts:
        for name in ("classmate", "stranger"):
            expected = getattr(attempt, name)
            if expected is None:
                continue
            who: Student = getattr(school, name)
            url = attempt.url(school.worlds)
            response = await who.request(attempt.method, url, **attempt.kwargs(school.worlds))
            said = f"{name}: {attempt.method} {attempt.route} -> {response.status_code}"
            try:
                assert response.status_code in expected, f"{said} {response.text[:200]}"
                _shows_nothing_of_hers(school, response.text, said, shared_ok=name == "classmate")
                if attempt.check is not None:
                    await attempt.check(school, response)
            except AssertionError as problem:
                problems.append(str(problem).split("\nassert")[0])
    return problems


def _shows_nothing_of_hers(school: School, body: str, said: str, *, shared_ok: bool) -> None:
    assert MARK not in body, f"{said} shows what she wrote: {body[:300]}"
    keys = PERSONAL if shared_ok else PERSONAL + SHARED
    shown = [k for k in keys if school.worlds["owner"][k] in body]
    assert not shown, f"{said} shows her {shown}: {body[:300]}"


def _changes(before: dict, after: dict) -> dict[str, dict[str, list]]:
    changed = {}
    for table in before:
        gone = [r for r in before[table] if r not in after[table]]
        new = [r for r in after[table] if r not in before[table]]
        if gone or new:
            changed[table] = {"gone": gone[:3], "new": new[:3]}
    return changed


async def test_others_cannot_read_or_change_her_things(school):
    before = await school.rows()
    problems = await _send_all(school, REFUSED)
    assert not problems, "\n".join(problems)
    assert _changes(before, await school.rows()) == {}, "a refused request changed something"

    problems = await _send_all(school, HARMLESS)
    assert not problems, "\n".join(problems)


async def test_a_classmate_shares_the_slides_and_nothing_personal(school):
    owner, mate, w = school.owner, school.classmate, school.worlds["owner"]
    course, material = w["course"], w["material"]
    assert (await mate.ok("GET", f"{V1}/courses/{course}"))["role"] == "student"
    listed = await mate.ok("GET", f"{V1}/courses/{course}/materials")
    assert [m["id"] for m in listed] == [material]
    for tail in ("status", "view", "pages/2", "file"):
        response = await mate.get(f"{V1}/materials/{material}/{tail}")
        assert response.status_code == 200, f"{tail}: {response.text[:200]}"

    # Her own marks, notes, files and history, never the owner's.
    roadmap = await mate.ok("GET", f"{V1}/courses/{course}/roadmap")
    assert not next(t for t in roadmap["topics"] if t["id"] == w["topic"])["my"]["done"]
    assert (await mate.ok("GET", f"{V1}/materials/{material}/notes")) == []
    assert (await mate.ok("GET", f"{V1}/courses/{course}/past-papers")) == []
    assert (await mate.ok("GET", f"{V1}/chat/threads", params={"course_id": course})) == []
    assert (await mate.ok("GET", f"{V1}/exams", params={"course_id": course})) == []
    plan = await mate.get(f"{V1}/study-plans/active", params={"course_id": course})
    assert plan.status_code in (200, 404) and w["plan"] not in plan.text

    # The owner's exam closes her tutor and quizzes, not her classmate's.
    thread = await mate.ok("POST", f"{V1}/chat/threads", json={"course_id": course})
    url = f"{V1}/chat/threads/{thread['id']}/messages"
    due = await mate.ok("POST", url, json={"content": "What's due?"})
    _shows_nothing_of_hers(school, json.dumps(due), "classmate's what's due", shared_ok=True)
    asked = await mate.ok("POST", url, json={"content": "What are arrays?"})
    assert asked["assistant_message"]["citations"], asked  # the shared slides answer her
    await mate.ok("POST", f"{V1}/quizzes", json={"material_id": material})

    # What she does in the course stays hers.
    await mate.ok("POST", f"{V1}/topics/{w['topic2']}/complete", json={"completed": True})
    drawing = {"strokes": [], "notes": [{"x": 0.2, "y": 0.2, "text": "mine", "color": "#16a34a"}]}
    await mate.ok("PUT", f"{V1}/materials/{material}/notes/2", json=drawing)
    session = await mate.ok(
        "POST", f"{V1}/study-sessions", json={"course_id": course, "restudy": False}
    )
    assert session["id"] != w["session"]
    paper = ("files", ("mine.pdf", FINAL, "application/pdf"))
    await mate.ok("POST", f"{V1}/courses/{course}/past-papers", files=[paper])

    notes = await owner.ok("GET", f"{V1}/materials/{material}/notes")
    assert [n["text"] for page in notes for n in page["notes"]] == [f"{MARK} note"]
    marks = await _rows_of(school, "user_topic_progress", user_id=str(owner.id))
    assert [m["topic_id"] for m in marks] == [w["topic"]]
    [mine] = await _rows_of(school, "study_sessions", id=w["session"])
    assert mine["state"] == "reading"  # her session is still open
    assert [p["id"] for p in await owner.ok("GET", f"{V1}/courses/{course}/past-papers")] == [
        w["paper"]
    ]


LISTS = [
    "/courses", "/tasks", "/events", "/notifications", "/notifications/count", "/flashcards",
    "/review/due", "/review/count", "/study-sessions", "/study-plans/today", "/group",
    "/exams", "/stats/overview", "/stats/activity", "/stats/weak-topics", "/stats/streak",
    "/me", "/me/streak", "/me/usage", "/me/export",
]  # fmt: skip


async def test_their_lists_and_exports_hold_nothing_of_hers(school):
    for name in ("classmate", "stranger"):
        who: Student = getattr(school, name)
        for path in LISTS:
            response = await who.get(f"{V1}{path}")
            said = f"{name}: GET {path} -> {response.status_code}"
            assert response.status_code == 200, f"{said} {response.text[:200]}"
            _shows_nothing_of_hers(school, response.text, said, shared_ok=name == "classmate")


# ---- the guard ---------------------------------------------------------------

ID_NAME = re.compile(r"(^|_)ids?$")


def _ids_requests_carry(app) -> set[tuple[str, str, str]]:
    """Every id the API accepts: route parts, query values, body fields."""
    spec = app.openapi()
    schemas = spec["components"]["schemas"]
    found = set()
    for route, operations in spec["paths"].items():
        for method, op in operations.items():
            for param in op.get("parameters", []):
                where, name = param["in"], param["name"]
                if where == "path" or (where == "query" and ID_NAME.search(name)):
                    found.add((method.upper(), route, f"{where}:{name}"))
            for content in op.get("requestBody", {}).get("content", {}).values():
                ref = content.get("schema", {}).get("$ref")
                fields = schemas[ref.rsplit("/", 1)[-1]].get("properties", {}) if ref else {}
                found |= {(method.upper(), route, f"body:{f}") for f in fields if ID_NAME.search(f)}
    return found


def test_every_id_a_request_can_carry_is_tried_here(settings):
    carried = _ids_requests_carry(create_app(settings))
    tried = set().union(*(attempt.covers() for attempt in REFUSED + HARMLESS))
    missing = sorted(carried - tried)
    assert not missing, (
        "Try these requests with another student's ids in test_isolation.py: "
        + "; ".join(f"{m} {r} ({w})" for m, r, w in missing)
    )
