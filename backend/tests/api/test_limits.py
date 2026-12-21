"""Daily limits: questions to the tutor and quizzes started, per person per
day. Site admins have none."""

import uuid

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import get_settings
from app.core.security import JWTVerifier
from app.main import create_app
from app.repositories.allowed_user_repo import AllowedUserRepository
from tests.api.helpers import create_course, upload
from tests.api.test_ask import SLIDES
from tests.api.test_auth import bearer
from tests.factories.files import make_pdf
from tests.fakes.tokens import SUPABASE_URL, StaticJWKClient, make_token

CHAT = "/api/v1/chat/threads"


@pytest.fixture
async def limited(settings, _migrated):
    """Signed-in app with tiny limits: 2 questions and 1 quiz a day."""
    secured = settings.model_copy(
        update={
            "auth_mode": "supabase",
            "supabase_url": SUPABASE_URL,
            "admin_emails": "me@uni.edu",
            "daily_chat_limit": 2,
            "daily_quiz_limit": 1,
            "daily_flashcard_limit": 1,
        }
    )
    app = create_app(secured)
    app.dependency_overrides[get_settings] = lambda: secured
    async with app.router.lifespan_context(app):
        app.state.jwt_verifier = JWTVerifier(SUPABASE_URL, jwk_client=StaticJWKClient())
        async with app.state.session_factory() as session:
            await AllowedUserRepository(session).add("friend@uni.edu", added_by=None)
            await session.commit()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            yield c


class _As:
    """One person's requests, with a token that stays the same person."""

    def __init__(self, client: AsyncClient, email: str):
        self.client = client
        self.headers = bearer(make_token(email=email, sub=str(uuid.uuid4())))

    async def get(self, url, **kw):
        return await self.client.get(url, headers=self.headers, **kw)

    async def post(self, url, **kw):
        return await self.client.post(url, headers=self.headers, **kw)


async def _course_with_slides(person: _As) -> tuple[str, str]:
    course_id = await create_course(person, "Databases")
    material = await upload(person, course_id, "Lecture3.pdf", make_pdf(SLIDES))
    return course_id, material.json()["material_id"]


async def test_questions_stop_at_the_daily_limit(limited):
    friend = _As(limited, "friend@uni.edu")
    course_id, _ = await _course_with_slides(friend)
    thread = (await friend.post(CHAT, json={"course_id": course_id})).json()["id"]

    for _ in range(2):
        ok = await friend.post(f"{CHAT}/{thread}/messages", json={"content": "What is 3NF?"})
        assert ok.status_code == 200, ok.text
    usage = (await friend.get("/api/v1/me/usage")).json()
    assert usage["questions_used"] == 2 and usage["questions_limit"] == 2

    over = await friend.post(f"{CHAT}/{thread}/messages", json={"content": "And BCNF?"})
    assert over.status_code == 429
    assert "daily limit" in over.json()["error"]["message"]
    streamed = await friend.post(f"{CHAT}/{thread}/messages/stream", json={"content": "And BCNF?"})
    assert streamed.status_code == 429  # a plain error, before any streaming


async def test_quizzes_stop_at_the_daily_limit(limited):
    friend = _As(limited, "friend@uni.edu")
    _, material_id = await _course_with_slides(friend)
    first = await friend.post("/api/v1/quizzes", json={"material_id": material_id, "count": 1})
    assert first.status_code == 201, first.text
    second = await friend.post("/api/v1/quizzes", json={"material_id": material_id, "count": 1})
    assert second.status_code == 429
    assert (await friend.get("/api/v1/me/usage")).json()["quizzes_used"] == 1


async def test_making_flashcards_stops_at_the_daily_limit(limited):
    friend = _As(limited, "friend@uni.edu")
    _, material_id = await _course_with_slides(friend)
    url = f"/api/v1/materials/{material_id}/flashcards/draft"
    first = await friend.post(url, json={"ranges": [{"page_from": 1, "page_to": 2}]})
    assert first.status_code == 200, first.text
    second = await friend.post(url, json={"ranges": [{"page_from": 1, "page_to": 2}]})
    assert second.status_code == 429
    assert "daily limit" in second.json()["error"]["message"]


async def test_the_site_admin_has_no_limit(limited):
    me = _As(limited, "me@uni.edu")
    _, material_id = await _course_with_slides(me)
    for _ in range(2):
        made = await me.post("/api/v1/quizzes", json={"material_id": material_id, "count": 1})
        assert made.status_code == 201, made.text
    usage = (await me.get("/api/v1/me/usage")).json()
    assert usage["quizzes_used"] == 2 and usage["quizzes_limit"] is None


async def test_one_off_ask_is_for_the_admin_only(limited):
    friend = _As(limited, "friend@uni.edu")
    course_id, _ = await _course_with_slides(friend)
    response = await friend.post("/api/v1/ask", json={"course_id": course_id, "question": "3NF?"})
    assert response.status_code == 403
