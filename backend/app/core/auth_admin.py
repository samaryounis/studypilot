"""Creating, updating and deleting sign-in accounts (Supabase Auth's admin API).

The Admin page uses this, and Settings when someone deletes their account. It
needs the project's secret key, which stays on the server. AUTH_MODE=dev uses
InMemoryAuthAdmin instead, so both also work locally and in tests without
Supabase."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

import httpx

from app.core.errors import AppError


class AuthAdminError(AppError):
    code, status_code = "auth_admin_error", 502


class EmailTaken(AppError):
    code, status_code = "email_exists", 409


@dataclass(frozen=True)
class AuthAccount:
    id: uuid.UUID
    email: str  # lowercase
    created_at: datetime | None
    last_sign_in_at: datetime | None


class AuthAdmin(Protocol):
    async def list_accounts(self) -> list[AuthAccount]: ...
    async def create_account(self, email: str, password: str) -> AuthAccount: ...
    async def set_password(self, account_id: uuid.UUID, password: str) -> None: ...
    async def delete_account(self, account_id: uuid.UUID) -> None: ...


class SupabaseAuthAdmin:
    PAGE_SIZE = 1000  # a few friends: one page is plenty

    def __init__(
        self,
        supabase_url: str,
        secret_key: str,
        transport: httpx.AsyncBaseTransport | None = None,  # injectable for tests
    ):
        self._client = httpx.AsyncClient(
            base_url=f"{supabase_url.rstrip('/')}/auth/v1/admin",
            headers={"apikey": secret_key, "Authorization": f"Bearer {secret_key}"},
            timeout=30,
            transport=transport,
        )

    async def list_accounts(self) -> list[AuthAccount]:
        response = await self._client.get("/users", params={"page": 1, "per_page": self.PAGE_SIZE})
        self._check(response, "list accounts")
        return [_account(u) for u in response.json().get("users", [])]

    async def create_account(self, email: str, password: str) -> AuthAccount:
        # email_confirm: the account works at once and no email is sent (the
        # free email sender allows only a few emails an hour).
        response = await self._client.post(
            "/users", json={"email": email, "password": password, "email_confirm": True}
        )
        if response.status_code == 422 and "exist" in response.text.lower():
            raise EmailTaken("This email already has an account.")
        self._check(response, "create the account")
        return _account(response.json())

    async def set_password(self, account_id: uuid.UUID, password: str) -> None:
        response = await self._client.put(f"/users/{account_id}", json={"password": password})
        self._check(response, "set the password")

    async def delete_account(self, account_id: uuid.UUID) -> None:
        response = await self._client.delete(f"/users/{account_id}")
        if response.status_code != 404:  # already gone is fine
            self._check(response, "delete the account")

    async def aclose(self) -> None:
        await self._client.aclose()

    @staticmethod
    def _check(response: httpx.Response, action: str) -> None:
        if response.is_error:
            # The body is Supabase's message; it never contains the key.
            raise AuthAdminError(f"Could not {action} ({response.status_code}).")


class InMemoryAuthAdmin:
    """Accounts kept in memory: AUTH_MODE=dev and tests."""

    def __init__(self) -> None:
        self.accounts: dict[str, AuthAccount] = {}
        self.passwords: dict[str, str] = {}

    async def list_accounts(self) -> list[AuthAccount]:
        return list(self.accounts.values())

    async def create_account(self, email: str, password: str) -> AuthAccount:
        email = email.lower()
        if email in self.accounts:
            raise EmailTaken("This email already has an account.")
        account = AuthAccount(uuid.uuid4(), email, datetime.now(UTC), None)
        self.accounts[email] = account
        self.passwords[email] = password
        return account

    async def set_password(self, account_id: uuid.UUID, password: str) -> None:
        for email, account in self.accounts.items():
            if account.id == account_id:
                self.passwords[email] = password
                return
        raise AuthAdminError("Could not set the password (404).")

    async def delete_account(self, account_id: uuid.UUID) -> None:
        for email, account in list(self.accounts.items()):
            if account.id == account_id:
                del self.accounts[email]
                self.passwords.pop(email, None)


class UnavailableAuthAdmin:
    """AUTH_MODE=supabase without SUPABASE_SECRET_KEY: say so, never pretend."""

    async def list_accounts(self) -> list[AuthAccount]:
        raise AuthAdminError("Managing accounts needs SUPABASE_SECRET_KEY on the server.")

    async def create_account(self, email: str, password: str) -> AuthAccount:
        return await self.list_accounts()  # type: ignore[return-value]

    async def set_password(self, account_id: uuid.UUID, password: str) -> None:
        await self.list_accounts()

    async def delete_account(self, account_id: uuid.UUID) -> None:
        await self.list_accounts()


def _account(data: dict) -> AuthAccount:
    return AuthAccount(
        id=uuid.UUID(data["id"]),
        email=(data.get("email") or "").lower(),
        created_at=_time(data.get("created_at")),
        last_sign_in_at=_time(data.get("last_sign_in_at")),
    )


def _time(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None
