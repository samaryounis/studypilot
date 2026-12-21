"""AdminService: who may use the app (the Admin page). Only site admins
(ADMIN_EMAILS) may call it. Other admin tools from the plan (usage, flagged
questions) can join here later."""

import secrets
import string

from app.core.auth_admin import AuthAccount, AuthAdmin, EmailTaken
from app.core.errors import Conflict, Forbidden, NotFound
from app.core.types import CurrentUser
from app.repositories.allowed_user_repo import AllowedUserRepository
from app.schemas.admin import (
    AccessGrantedOut,
    AllowedUserCreate,
    AllowedUserOut,
    PasswordResetOut,
)

# No look-alike characters (0/O, 1/l/I): the password is read and typed by hand.
_ALPHABET = "".join(c for c in string.ascii_letters + string.digits if c not in "0O1lI")


def temp_password() -> str:
    return "Sp-" + "".join(secrets.choice(_ALPHABET) for _ in range(10))


class AdminService:
    def __init__(
        self, allowed: AllowedUserRepository, auth_admin: AuthAdmin, admin_emails: set[str]
    ):
        self.allowed = allowed
        self.auth_admin = auth_admin
        self.admin_emails = admin_emails

    async def list_users(self, admin: CurrentUser) -> list[AllowedUserOut]:
        _require_admin(admin)
        accounts = await self._accounts()
        users = [_out(e, True, None, accounts.get(e)) for e in sorted(self.admin_emails)]
        users += [
            _out(row.email, False, row.created_at, accounts.get(row.email))
            for row in await self.allowed.list()
            if row.email not in self.admin_emails
        ]
        return users

    async def add_user(self, admin: CurrentUser, req: AllowedUserCreate) -> AccessGrantedOut:
        """Gives access. Creates the sign-in account (no email is sent) with a
        temporary password, unless the person already has one."""
        _require_admin(admin)
        email = req.email
        if email in self.admin_emails or await self.allowed.is_allowed(email):
            raise Conflict("This email already has access.")
        password: str | None = temp_password()
        try:
            account: AuthAccount | None = await self.auth_admin.create_account(email, password)
        except EmailTaken:
            account, password = (await self._accounts()).get(email), None
        await self.allowed.add(email, added_by=admin.id)
        rows = {r.email: r for r in await self.allowed.list()}
        return AccessGrantedOut(
            user=_out(email, False, rows[email].created_at, account), temp_password=password
        )

    async def reset_password(self, admin: CurrentUser, email: str) -> PasswordResetOut:
        _require_admin(admin)
        email = email.lower()
        if email == admin.email.lower():
            raise Conflict("Change your own password from your account menu.")
        if email not in self.admin_emails and not await self.allowed.is_allowed(email):
            raise NotFound("This email doesn't have access.")
        account = (await self._accounts()).get(email)
        password = temp_password()
        if account is None:  # access given before the account existed
            await self.auth_admin.create_account(email, password)
        else:
            await self.auth_admin.set_password(account.id, password)
        return PasswordResetOut(temp_password=password)

    async def remove_user(self, admin: CurrentUser, email: str) -> None:
        """Takes access away. The account and its data stay, so adding the
        email again restores everything."""
        _require_admin(admin)
        email = email.lower()
        if email in self.admin_emails:
            raise Conflict("Admins are set in the server settings (ADMIN_EMAILS).")
        if not await self.allowed.remove(email):
            raise NotFound("This email doesn't have access.")

    async def _accounts(self) -> dict[str, AuthAccount]:
        return {a.email: a for a in await self.auth_admin.list_accounts()}


def _require_admin(user: CurrentUser) -> None:
    if not user.is_admin:
        raise Forbidden("Only the site admin can do this.")


def _out(email, is_admin, added_at, account: AuthAccount | None) -> AllowedUserOut:
    return AllowedUserOut(
        email=email,
        is_admin=is_admin,
        has_account=account is not None,
        added_at=added_at,
        last_sign_in_at=account.last_sign_in_at if account else None,
    )
