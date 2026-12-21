"""The Admin page's API: giving and taking access, temporary passwords."""

from tests.api.test_auth import auth_client, bearer  # noqa: F401  (fixture)
from tests.fakes.tokens import make_token

API = "/api/v1/admin/users"


def _auth_admin(client):
    return client._transport.app.state.auth_admin


async def test_admin_adds_a_friend_with_a_temporary_password(client):
    # AUTH_MODE=dev: the dev user is the site admin; accounts are in memory.
    response = await client.post(API, json={"email": "  Friend@Uni.edu "})
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["user"]["email"] == "friend@uni.edu"
    assert body["user"]["has_account"] is True
    password = body["temp_password"]
    assert password.startswith("Sp-") and len(password) == 13
    assert _auth_admin(client).passwords["friend@uni.edu"] == password

    users = (await client.get(API)).json()
    assert [(u["email"], u["is_admin"]) for u in users] == [("friend@uni.edu", False)]

    again = await client.post(API, json={"email": "friend@uni.edu"})
    assert again.status_code == 409


async def test_existing_account_keeps_its_password(client):
    await _auth_admin(client).create_account("old@uni.edu", "their-own-password")
    body = (await client.post(API, json={"email": "old@uni.edu"})).json()
    assert body["temp_password"] is None
    assert _auth_admin(client).passwords["old@uni.edu"] == "their-own-password"


async def test_reset_password_and_remove(client):
    await client.post(API, json={"email": "friend@uni.edu"})
    reset = await client.post(f"{API}/friend@uni.edu/reset-password")
    assert reset.status_code == 200
    assert _auth_admin(client).passwords["friend@uni.edu"] == reset.json()["temp_password"]

    assert (await client.delete(f"{API}/Friend@uni.edu")).status_code == 204
    assert (await client.get(API)).json() == []
    assert (await client.delete(f"{API}/friend@uni.edu")).status_code == 404
    assert (await client.post(f"{API}/friend@uni.edu/reset-password")).status_code == 404


async def test_bad_email_is_422(client):
    assert (await client.post(API, json={"email": "not-an-email"})).status_code == 422


async def test_me_says_who_is_admin(client):
    assert (await client.get("/api/v1/me")).json()["is_admin"] is True


async def test_only_the_site_admin_may_manage_access(auth_client):  # noqa: F811
    friend = bearer(make_token(email="friend@uni.edu"))
    me = bearer(make_token(email="me@uni.edu"))
    assert (await auth_client.get("/api/v1/me", headers=friend)).json()["is_admin"] is False
    assert (await auth_client.get(API, headers=friend)).status_code == 403
    add = await auth_client.post(API, json={"email": "x@uni.edu"}, headers=friend)
    assert add.status_code == 403
    assert (await auth_client.get("/api/v1/me", headers=me)).json()["is_admin"] is True


async def test_removed_user_is_refused_and_admins_cannot_be_removed(auth_client):  # noqa: F811
    me = bearer(make_token(email="me@uni.edu"))
    friend = bearer(make_token(email="friend@uni.edu"))
    # No SUPABASE_SECRET_KEY in this test app: removing needs no account calls.
    assert (await auth_client.delete(f"{API}/friend@uni.edu", headers=me)).status_code == 204
    refused = await auth_client.get("/api/v1/courses", headers=friend)
    assert refused.status_code == 403
    assert (await auth_client.delete(f"{API}/me@uni.edu", headers=me)).status_code == 409


async def test_without_the_secret_key_the_page_explains(auth_client):  # noqa: F811
    me = bearer(make_token(email="me@uni.edu"))
    response = await auth_client.get(API, headers=me)
    assert response.status_code == 502
    assert "SUPABASE_SECRET_KEY" in response.json()["error"]["message"]
