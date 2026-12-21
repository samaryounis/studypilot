"""Sign-in through HTTP: AUTH_MODE=supabase with tokens made by the tests."""

import uuid

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import get_settings
from app.core.security import JWTVerifier
from app.main import create_app
from app.repositories.allowed_user_repo import AllowedUserRepository
from tests.fakes.tokens import SUPABASE_URL, StaticJWKClient, make_token


@pytest.fixture
async def auth_client(settings, _migrated):
    secured = settings.model_copy(
        update={
            "auth_mode": "supabase",
            "supabase_url": SUPABASE_URL,
            "admin_emails": "Me@Uni.edu",
        }
    )
    app = create_app(secured)
    app.dependency_overrides[get_settings] = lambda: secured
    async with app.router.lifespan_context(app):
        app.state.jwt_verifier = JWTVerifier(SUPABASE_URL, jwk_client=StaticJWKClient())
        async with app.state.session_factory() as session:  # access given on the Admin page
            await AllowedUserRepository(session).add("Friend@Uni.edu", added_by=None)
            await session.commit()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            yield c


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def test_no_token_is_401(auth_client):
    response = await auth_client.get("/api/v1/courses")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


async def test_bad_token_is_401(auth_client):
    response = await auth_client.get("/api/v1/courses", headers=bearer("garbage"))
    assert response.status_code == 401


async def test_signed_in_but_not_allowed_is_403(auth_client):
    token = make_token(email="stranger@gmail.com")
    response = await auth_client.get("/api/v1/courses", headers=bearer(token))
    assert response.status_code == 403


async def test_allowed_user_gets_their_own_profile(auth_client):
    user_id = str(uuid.uuid4())
    token = make_token(email="friend@uni.edu", sub=user_id)  # email case doesn't matter
    me = await auth_client.get("/api/v1/me", headers=bearer(token))
    assert me.status_code == 200
    assert me.json()["id"] == user_id
    assert me.json()["email"] == "friend@uni.edu"


async def test_users_do_not_see_each_others_courses(auth_client):
    mine = bearer(make_token(email="me@uni.edu"))
    theirs = bearer(make_token(email="friend@uni.edu"))
    created = await auth_client.post("/api/v1/courses", json={"name": "Mine"}, headers=mine)
    assert created.status_code == 201
    assert [c["name"] for c in (await auth_client.get("/api/v1/courses", headers=mine)).json()] == [
        "Mine"
    ]
    assert (await auth_client.get("/api/v1/courses", headers=theirs)).json() == []
    other = await auth_client.get(f"/api/v1/courses/{created.json()['id']}", headers=theirs)
    assert other.status_code == 404


async def test_health_needs_no_sign_in(auth_client):
    assert (await auth_client.get("/api/v1/health")).status_code == 200


async def test_users_cannot_rename_or_delete_each_others_courses(auth_client):
    mine = bearer(make_token(email="me@uni.edu"))
    theirs = bearer(make_token(email="friend@uni.edu"))
    created = await auth_client.post("/api/v1/courses", json={"name": "Mine"}, headers=mine)
    url = f"/api/v1/courses/{created.json()['id']}"
    assert (await auth_client.patch(url, json={"name": "X"}, headers=theirs)).status_code == 404
    assert (await auth_client.delete(url, headers=theirs)).status_code == 404
    assert (await auth_client.get(url, headers=mine)).json()["name"] == "Mine"
