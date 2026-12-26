"""My data: downloading all of it, and deleting my account (F18)."""

import json
import uuid
from pathlib import Path

from sqlalchemy import select

from app.core.auth_admin import InMemoryAuthAdmin, UnavailableAuthAdmin
from app.db.models import AllowedUser, Course, CourseMember, Event, Material, PastPaper, Profile
from tests.api.helpers import create_course, upload
from tests.api.test_auth import bearer
from tests.api.test_past_papers import FINAL, people  # noqa: F401  (people: the fixture)
from tests.api.test_past_papers import _upload as upload_paper
from tests.api.test_roadmap import SLIDES
from tests.factories.files import make_pdf
from tests.fakes.tokens import make_token

ME = "/api/v1/me"
SOON = "2027-01-10T09:00:00+02:00"


class _Person:
    """A signed-in person with a sign-in account the test can check."""

    def __init__(self, client, email: str, account_id: uuid.UUID | None = None):
        self.client = client
        self.email = email
        self.id = account_id or uuid.uuid4()
        self.headers = bearer(make_token(email=email, sub=str(self.id)))

    async def get(self, url, **kw):
        return await self.client.get(url, headers=self.headers, **kw)

    async def post(self, url, **kw):
        return await self.client.post(url, headers=self.headers, **kw)

    async def delete_account(self, body=None):
        return await self.client.request(
            "DELETE", ME, headers=self.headers, json={"confirm": True} if body is None else body
        )


def _state(client):
    return client._transport.app.state


def _accounts(client) -> InMemoryAuthAdmin:
    """Sign-in accounts kept in memory (the fixture's server has no secret key)."""
    state = _state(client)
    if not isinstance(state.auth_admin, InMemoryAuthAdmin):
        state.auth_admin = InMemoryAuthAdmin()
    return state.auth_admin


async def _signed_up(client, email: str) -> _Person:
    """Someone with a sign-in account, as after signing up."""
    account = await _accounts(client).create_account(email, "a-long-password")
    return _Person(client, email, account.id)


async def _event(person: _Person, title: str, course_id: str | None = None) -> None:
    body = {"title": title, "type": "exam", "starts_at": SOON, "course_id": course_id}
    response = await person.post("/api/v1/events", json=body)
    assert response.status_code == 201, response.text


async def _task(person: _Person, title: str) -> None:
    response = await person.post("/api/v1/tasks", json={"title": title})
    assert response.status_code == 201, response.text


async def _rows(client, query):
    async with _state(client).session_factory() as session:
        return list((await session.execute(query)).scalars())


async def test_the_download_holds_all_my_data_and_nothing_of_anyone_else(people):  # noqa: F811
    me, other = _Person(people, "friend@uni.edu"), _Person(people, "other@uni.edu")
    course_id = await create_course(me, "Data Structures")
    await _event(me, "Midterm", course_id)
    await _task(me, "Revise heaps")
    beat = {"course_id": course_id, "active_seconds": 30}
    assert (await me.post("/api/v1/stats/heartbeat", json=beat)).status_code == 204
    secret_course = await create_course(other, "Other's secret course")
    await _event(other, "Other's private exam", secret_course)
    await _task(other, "Other's private task")

    response = await me.get(f"{ME}/export")
    assert response.status_code == 200, response.text
    assert response.headers["content-disposition"].startswith(
        'attachment; filename="studypilot-data-'
    )
    body = response.json()
    assert body["app"] == "StudyPilot" and body["format_version"] == 1
    assert body["profile"]["email"] == "friend@uni.edu"
    assert body["profile"]["id"] == str(me.id)
    data = body["data"]
    assert [c["name"] for c in data["courses"]] == ["Data Structures"]
    assert data["courses"][0]["role"] == "admin"
    assert [e["title"] for e in data["events"]] == ["Midterm"]
    assert [t["title"] for t in data["tasks"]] == ["Revise heaps"]
    assert [d["seconds"] for d in data["study_time"]] == [30]
    for section in ("quizzes", "answers", "tutor_chats", "tutor_messages", "past_papers"):
        assert data[section] == []

    everything = json.dumps(body)
    assert "Other's" not in everything
    assert str(other.id) not in everything and secret_course not in everything
    theirs = (await other.get(f"{ME}/export")).json()["data"]
    assert [e["title"] for e in theirs["events"]] == ["Other's private exam"]


async def test_deleting_my_account_removes_my_data_and_keeps_everyone_elses(
    people,  # noqa: F811
    settings,
):
    def stored(path: str) -> bool:
        return (Path(settings.storage_dir) / path).exists()

    me = await _signed_up(people, "friend@uni.edu")
    other = await _signed_up(people, "other@uni.edu")

    # Mine alone: a course with slides, an old exam, an event and a task.
    solo = await create_course(me, "Data Structures")
    slides = await upload(me, solo, "Lecture5.pdf", make_pdf(SLIDES))
    assert slides.status_code in (200, 201, 202), slides.text
    paper = await upload_paper(me, solo, ("final.pdf", FINAL, "application/pdf"))
    assert paper.status_code == 202, paper.text
    await _event(me, "Midterm", solo)
    await _task(me, "Revise heaps")
    # Someone else's things.
    theirs = await create_course(other, "Algorithms")
    await _event(other, "Their exam", theirs)

    # A course someone else is in too: it stays, with the slides I put there.
    shared = await create_course(me, "Shared Course")
    shared_slides = await upload(me, shared, "Shared.pdf", make_pdf(SLIDES[:4]))
    async with _state(people).session_factory() as session:
        session.add(CourseMember(course_id=uuid.UUID(shared), user_id=other.id, role="student"))
        await session.commit()

    files = [
        m.storage_path
        for m in await _rows(people, select(Material).where(Material.uploaded_by == me.id))
    ]
    papers = await _rows(people, select(PastPaper).where(PastPaper.user_id == me.id))
    paper_files = [f["path"] for f in papers[0].files]
    assert files and paper_files and all(map(stored, files + paper_files))

    response = await me.delete_account()
    assert response.status_code == 204, response.text

    # My data, my course alone, its files and my old exam are gone.
    assert await _rows(people, select(Profile).where(Profile.id == me.id)) == []
    assert await _rows(people, select(Course).where(Course.id == uuid.UUID(solo))) == []
    assert await _rows(people, select(Event).where(Event.user_id == me.id)) == []
    assert await _rows(people, select(PastPaper).where(PastPaper.user_id == me.id)) == []
    shared_file = shared_slides.json()["material_id"]
    solo_files = [f for f in files if f.startswith(solo)]
    assert not any(map(stored, solo_files + paper_files))
    # So is my sign-in and my access; signing up again with a new link works.
    assert {a.email for a in await _accounts(people).list_accounts()} == {other.email}
    emails = await _rows(people, select(AllowedUser.email))
    assert me.email not in emails and other.email in emails
    assert (await me.get(ME)).status_code == 403

    # The shared course stays, with my slides (no longer under my name).
    [kept] = await _rows(people, select(Material).where(Material.id == uuid.UUID(shared_file)))
    assert kept.uploaded_by is None and stored(kept.storage_path)
    courses = (await other.get("/api/v1/courses")).json()
    assert {c["name"] for c in courses} == {"Algorithms", "Shared Course"}
    events = (await other.get("/api/v1/events")).json()
    assert [e["title"] for e in events] == ["Their exam"]


async def test_deleting_needs_a_yes_and_never_removes_the_site_admin(people):  # noqa: F811
    me = await _signed_up(people, "friend@uni.edu")
    await create_course(me, "Data Structures")
    for body in ({}, {"confirm": False}, {"confirm": "yes"}, {"confirm": True, "why": "x"}):
        response = await me.delete_account(body)
        assert response.status_code == 422, body
    assert (await me.get("/api/v1/courses")).json()[0]["name"] == "Data Structures"

    admin = _Person(people, "me@uni.edu")
    await create_course(admin, "My class")
    response = await admin.delete_account()
    assert response.status_code == 403
    assert "site admin" in response.json()["error"]["message"]
    assert (await admin.get("/api/v1/courses")).json()[0]["name"] == "My class"


async def test_if_the_sign_in_cant_be_deleted_nothing_is(people):  # noqa: F811
    me = await _signed_up(people, "friend@uni.edu")
    course_id = await create_course(me, "Data Structures")
    await _task(me, "Revise heaps")
    _state(people).auth_admin = UnavailableAuthAdmin()

    response = await me.delete_account()
    assert response.status_code == 502

    assert (await me.get("/api/v1/courses")).json()[0]["id"] == course_id
    assert [t["title"] for t in (await me.get("/api/v1/tasks")).json()] == ["Revise heaps"]
    assert me.email in await _rows(people, select(AllowedUser.email))
