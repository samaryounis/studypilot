"""Signing up with the invite code from the shared link, and the Admin page's
control of that code."""

import uuid

from app.core.auth_admin import InMemoryAuthAdmin
from tests.api.test_auth import auth_client, bearer  # noqa: F401  (fixture)
from tests.fakes.tokens import make_token

INVITE = "/api/v1/admin/invite"
SIGNUP = "/api/v1/auth/signup"


def _signup(code: str, email: str = "new@uni.edu", password: str = "a-good-password") -> dict:
    return {"email": email, "password": password, "invite_code": code}


async def test_admin_makes_changes_and_stops_the_code(client):
    assert (await client.get(INVITE)).json() == {"code": None, "created_at": None}

    first = (await client.post(INVITE)).json()["code"]
    assert len(first) == 10 and first.isupper()
    assert (await client.get(INVITE)).json()["code"] == first

    second = (await client.post(INVITE)).json()["code"]
    assert second != first
    old = await client.post(SIGNUP, json=_signup(first))
    assert old.status_code == 422
    assert old.json()["error"]["message"].startswith("This invite code doesn't work")

    assert (await client.delete(INVITE)).json()["code"] is None
    assert (await client.post(SIGNUP, json=_signup(second))).status_code == 422


async def test_sign_up_with_the_code_makes_an_account_with_access(client):
    code = (await client.post(INVITE)).json()["code"]
    response = await client.post(
        SIGNUP, json=_signup(code.lower(), email=" New@Uni.edu ", password="my-password")
    )
    assert response.status_code == 201, response.text
    assert response.json() == {"email": "new@uni.edu"}

    auth_admin: InMemoryAuthAdmin = client._transport.app.state.auth_admin
    assert auth_admin.passwords["new@uni.edu"] == "my-password"
    users = (await client.get("/api/v1/admin/users")).json()
    assert [u["email"] for u in users] == ["new@uni.edu"]

    again = await client.post(SIGNUP, json=_signup(code, email="new@uni.edu"))
    assert again.status_code == 409
    assert again.json()["error"]["message"].startswith("This email already has an account")


async def test_sign_up_checks_the_password_and_email(client):
    code = (await client.post(INVITE)).json()["code"]
    assert (await client.post(SIGNUP, json=_signup(code, password="short"))).status_code == 422
    assert (await client.post(SIGNUP, json=_signup(code, email="not-an-email"))).status_code == 422


async def test_an_old_account_without_access_is_not_reopened(client):
    code = (await client.post(INVITE)).json()["code"]
    await client._transport.app.state.auth_admin.create_account("gone@uni.edu", "old-password")
    response = await client.post(SIGNUP, json=_signup(code, email="gone@uni.edu"))
    assert response.status_code == 409
    users = (await client.get("/api/v1/admin/users")).json()
    assert users == []


async def test_who_signed_up_can_use_the_app(auth_client):  # noqa: F811
    app = auth_client._transport.app
    app.state.auth_admin = InMemoryAuthAdmin()
    me = bearer(make_token(email="me@uni.edu"))
    code = (await auth_client.post(INVITE, headers=me)).json()["code"]

    stranger = bearer(make_token(email="pal@uni.edu", sub=str(uuid.uuid4())))
    assert (await auth_client.get("/api/v1/courses", headers=stranger)).status_code == 403
    signed_up = await auth_client.post(SIGNUP, json=_signup(code, email="pal@uni.edu"))
    assert signed_up.status_code == 201, signed_up.text
    assert (await auth_client.get("/api/v1/courses", headers=stranger)).status_code == 200


async def test_only_the_site_admin_manages_the_code(auth_client):  # noqa: F811
    friend = bearer(make_token(email="friend@uni.edu"))
    assert (await auth_client.get(INVITE, headers=friend)).status_code == 403
    assert (await auth_client.post(INVITE, headers=friend)).status_code == 403
    assert (await auth_client.delete(INVITE, headers=friend)).status_code == 403
