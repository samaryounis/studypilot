"""The AI usage log (spec §10.4): every call to a model is a row in
llm_usage, saying who asked, what for, the model, its tokens and how long it
took. The site admin's usage page sums them per person; each person's rows
are in their data export and go with their account."""

from decimal import Decimal

from sqlalchemy import select

from app.ai import usage
from app.ai.usage import UsageEvent
from app.core.asker import note_asker
from app.db.models import LLMUsage
from app.repositories.usage_repo import UsageRepository
from tests.api.helpers import create_course, upload
from tests.api.test_account import _accounts, _Person, _signed_up
from tests.api.test_ask import SLIDES
from tests.api.test_auth import auth_client  # noqa: F401  (fixture)
from tests.factories.files import make_pdf
from tests.fakes.llm import ScriptedLLM

ME, FRIEND = "me@uni.edu", "friend@uni.edu"  # the site admin, and a student she let in
USAGE = "/api/v1/admin/usage"
FAKE_MODEL = "fake-extractive-v1"


def _state(client):
    return client._transport.app.state


async def _rows(client) -> list[LLMUsage]:
    async with _state(client).session_factory() as session:
        return list((await session.scalars(select(LLMUsage).order_by(LLMUsage.created_at))).all())


async def _studies(person) -> tuple[str, str]:
    """Uploads slides, asks the tutor one question and starts a quiz: the
    course and file ids."""
    course_id = await create_course(person, "Databases")
    material = await upload(person, course_id, "Lecture3.pdf", make_pdf(SLIDES))
    assert material.status_code == 202, material.text
    thread = await person.post("/api/v1/chat/threads", json={"course_id": course_id})
    reply = await person.post(
        f"/api/v1/chat/threads/{thread.json()['id']}/messages", json={"content": "What is 3NF?"}
    )
    assert reply.json()["assistant_message"]["status"] == "answered", reply.text
    material_id = material.json()["material_id"]
    quiz = await person.post("/api/v1/quizzes", json={"material_id": material_id})
    assert quiz.status_code == 201, quiz.text
    return course_id, material_id


async def test_each_ai_call_is_logged_with_who_asked_and_what_for(auth_client):  # noqa: F811
    friend = await _signed_up(auth_client, FRIEND)
    course_id, _ = await _studies(friend)

    rows = await _rows(auth_client)
    assert {r.feature for r in rows} == {"embed", "chat", "quiz_gen"}
    assert {r.user_id for r in rows} == {friend.id}  # the upload's background work too
    for r in rows:
        assert r.latency_ms >= 0 and r.input_tokens > 0 and r.cost_estimate is None  # no prices
        if r.feature == "embed":  # the slides on upload, then the question
            assert r.model == _state(auth_client).embedder.model_name
            assert r.prompt_version is None and r.output_tokens == 0
        else:
            assert str(r.course_id) == course_id
            assert r.model == FAKE_MODEL and r.output_tokens > 0
            assert r.prompt_version.startswith("p")  # e.g. "p2_grounded_answer@v4"


async def test_a_call_is_logged_even_when_the_request_then_fails(client):
    course_id = await create_course(client)
    await upload(client, course_id, "Lecture3.pdf", make_pdf(SLIDES))
    thread = await client.post("/api/v1/chat/threads", json={"course_id": course_id})
    state = _state(client)
    broken = ScriptedLLM({"bad": 1}, {"bad": 2})  # two invalid replies: the AI "failed"
    broken.usage_sink = state.llm.usage_sink
    state.llm = broken

    response = await client.post(
        f"/api/v1/chat/threads/{thread.json()['id']}/messages", json={"content": "What is 3NF?"}
    )
    assert response.status_code == 503
    # The request saved nothing, but both calls were made, so both are counted.
    chat = [r for r in await _rows(client) if r.feature == "chat"]
    assert len(chat) == 2
    assert all(r.input_tokens == 0 for r in chat)  # this provider reports no tokens


async def test_work_nobody_asked_for_is_logged_without_a_person(client):
    note_asker(None)  # outside any request, as when catching up after a restart
    await _state(client).llm.usage_sink.record(UsageEvent("roadmap", "m1", "p4@v1", 10, 2, 5))
    [row] = await _rows(client)
    assert (row.user_id, row.feature, row.model, row.latency_ms) == (None, "roadmap", "m1", 5)


async def test_a_broken_log_never_breaks_the_ai_call(client, monkeypatch):
    said = []  # (the test run's migrations turn the app's loggers off: catch it here)
    monkeypatch.setattr(usage.logger, "exception", lambda msg, *args: said.append(msg % args))
    log = _state(client).llm.usage_sink
    await log.record(UsageEvent("not-a-feature", "m1", None, 1, 1, 1))  # refused by the table
    assert await _rows(client) == []
    assert said == ["Could not log an AI call (not-a-feature, m1)"]


async def test_the_site_admin_sees_who_used_the_ai_how_much(auth_client):  # noqa: F811
    _accounts(auth_client)  # sign-in accounts the server can list, for the emails
    admin, friend = _Person(auth_client, ME), await _signed_up(auth_client, FRIEND)
    await _studies(friend)
    async with _state(auth_client).session_factory() as session:  # a restart's catch-up
        await UsageRepository(session).record(
            user_id=None,
            course_id=None,
            feature="roadmap",
            model=FAKE_MODEL,
            prompt_version="p4_roadmap@v1",
            input_tokens=100,
            output_tokens=20,
            cost_estimate=None,
            latency_ms=900,
            at=(await _rows(auth_client))[-1].created_at,
        )
        await session.commit()
    rows = await _rows(auth_client)

    response = await admin.get(USAGE, params={"days": 1})
    assert response.status_code == 200, response.text
    report = response.json()
    assert report["days"] == 1 and report["calls"] == len(rows)
    assert report["input_tokens"] == sum(r.input_tokens for r in rows)
    assert report["cost_usd"] is None  # no AI_PRICES

    theirs, background = report["people"]  # most calls first
    assert (theirs["email"], theirs["name"]) == (FRIEND, "friend")
    assert theirs["user_id"] == str(friend.id)
    friends = [r for r in rows if r.user_id == friend.id]
    assert theirs["calls"] == len(friends)
    assert theirs["by_feature"] == {
        f: sum(1 for r in friends if r.feature == f) for f in ("embed", "chat", "quiz_gen")
    }
    assert theirs["last_used_at"] is not None
    assert background["user_id"] is None and background["email"] is None
    assert (background["calls"], background["by_feature"]) == (1, {"roadmap": 1})
    assert {m["model"] for m in report["models"]} == {
        FAKE_MODEL,
        _state(auth_client).embedder.model_name,
    }

    # Only the site admin: a student is refused, and the period is checked.
    assert (await friend.get(USAGE)).status_code == 403
    for days in (0, 91, "week"):
        assert (await admin.get(USAGE, params={"days": days})).status_code == 422


async def test_costs_come_from_the_prices_set_for_each_model(client):
    _state(client).llm.usage_sink.prices = {FAKE_MODEL: (1.0, 4.0)}  # USD per million tokens
    await _studies(client)
    rows = await _rows(client)
    priced = [r for r in rows if r.model == FAKE_MODEL]
    for r in priced:
        dollars = (r.input_tokens * 1.0 + r.output_tokens * 4.0) / 1_000_000
        assert r.cost_estimate == Decimal(str(round(dollars, 6)))
    assert all(r.cost_estimate is None for r in rows if r.feature == "embed")  # no price set

    report = (await client.get(USAGE, params={"days": 1})).json()
    total = round(float(sum(r.cost_estimate for r in priced)), 6)
    assert report["cost_usd"] == total
    by_model = {m["model"]: m["cost_usd"] for m in report["models"]}
    assert by_model == {FAKE_MODEL: total, _state(client).embedder.model_name: None}


async def test_my_ai_usage_is_in_my_export_and_goes_with_my_account(auth_client):  # noqa: F811
    friend = await _signed_up(auth_client, FRIEND)
    await _studies(friend)
    mine = await _rows(auth_client)

    exported = (await friend.get("/api/v1/me/export")).json()["data"]["ai_usage"]
    assert sorted(e["id"] for e in exported) == sorted(str(r.id) for r in mine)
    assert {e["feature"] for e in exported} == {"embed", "chat", "quiz_gen"}

    assert (await friend.delete_account()).status_code == 204
    assert await _rows(auth_client) == []
