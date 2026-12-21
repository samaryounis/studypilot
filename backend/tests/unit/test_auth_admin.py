"""SupabaseAuthAdmin against a fake Supabase (httpx MockTransport)."""

import json
import uuid

import httpx
import pytest

from app.core.auth_admin import AuthAdminError, EmailTaken, SupabaseAuthAdmin

ID = str(uuid.uuid4())


def _admin(handler) -> tuple[SupabaseAuthAdmin, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    return SupabaseAuthAdmin(
        "https://p.supabase.co/", "sb_secret_x", httpx.MockTransport(record)
    ), seen


async def test_create_account_confirms_the_email_and_sends_the_key():
    admin, seen = _admin(
        lambda r: httpx.Response(200, json={"id": ID, "email": "A@b.co", "created_at": None})
    )
    account = await admin.create_account("a@b.co", "Sp-secret")
    assert (account.id, account.email) == (uuid.UUID(ID), "a@b.co")
    [request] = seen
    assert request.url == "https://p.supabase.co/auth/v1/admin/users"
    assert request.headers["apikey"] == "sb_secret_x"
    assert json.loads(request.content) == {
        "email": "a@b.co",
        "password": "Sp-secret",
        "email_confirm": True,
    }


async def test_existing_email_is_reported():
    admin, _ = _admin(lambda r: httpx.Response(422, json={"code": "email_exists"}))
    with pytest.raises(EmailTaken):
        await admin.create_account("a@b.co", "x")


async def test_list_reads_last_sign_in():
    users = [{"id": ID, "email": "a@b.co", "last_sign_in_at": "2026-12-01T10:00:00Z"}]
    admin, seen = _admin(lambda r: httpx.Response(200, json={"users": users}))
    [account] = await admin.list_accounts()
    assert account.last_sign_in_at.year == 2026
    assert seen[0].url.params["per_page"] == "1000"


async def test_errors_never_echo_the_response():
    admin, _ = _admin(lambda r: httpx.Response(500, text="boom sb_secret_x"))
    with pytest.raises(AuthAdminError) as error:
        await admin.set_password(uuid.UUID(ID), "x")
    assert "sb_secret_x" not in str(error.value)
