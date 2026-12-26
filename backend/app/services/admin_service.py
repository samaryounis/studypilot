"""AdminService: the Admin page. Who may use the app, and who used the AI
how much (spec §10.4). Only site admins (ADMIN_EMAILS) may call it. Other
admin tools from the plan (flagged questions) can join here later."""

import secrets
import string
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal
from uuid import UUID

from app.core.auth_admin import AuthAccount, AuthAdmin, AuthAdminError, EmailTaken
from app.core.clock import Clock
from app.core.errors import Conflict, Forbidden, NotFound
from app.core.types import CurrentUser
from app.domain.srs import day_start
from app.repositories.account_repo import AccountRepository
from app.repositories.allowed_user_repo import AllowedUserRepository
from app.repositories.usage_repo import UsageRepository, UsageTotal
from app.schemas.admin import (
    AccessGrantedOut,
    AllowedUserCreate,
    AllowedUserOut,
    PasswordResetOut,
    UsageModelOut,
    UsagePersonOut,
    UsageReportOut,
)

DEFAULT_TZ = "Africa/Cairo"

# No look-alike characters (0/O, 1/l/I): the password is read and typed by hand.
_ALPHABET = "".join(c for c in string.ascii_letters + string.digits if c not in "0O1lI")


def temp_password() -> str:
    return "Sp-" + "".join(secrets.choice(_ALPHABET) for _ in range(10))


class AdminService:
    def __init__(
        self,
        allowed: AllowedUserRepository,
        auth_admin: AuthAdmin,
        admin_emails: set[str],
        usage: UsageRepository,
        accounts: AccountRepository,
        clock: Clock,
    ):
        self.allowed = allowed
        self.auth_admin = auth_admin
        self.admin_emails = admin_emails
        self.usage_log = usage
        self.accounts = accounts
        self.clock = clock

    async def usage(self, admin: CurrentUser, days: int) -> UsageReportOut:
        """Every AI call of the last `days` days (1: today), by the admin's
        own calendar: per person, with the features they used, and per model."""
        _require_admin(admin)
        now = self.clock.now()
        profile = await self.accounts.get_profile(admin.id)
        since = day_start(now, profile.timezone if profile else DEFAULT_TZ) - timedelta(
            days=days - 1
        )
        rows = await self.usage_log.usage_by_user(None, since, now)
        try:
            emails = {a.id: a.email for a in await self.auth_admin.list_accounts()}
        except AuthAdminError:  # no SUPABASE_SECRET_KEY: names only
            emails = {}
        emails[admin.id] = admin.email  # dev mode has no sign-in accounts
        people: dict[UUID | None, list[UsageTotal]] = defaultdict(list)
        models: dict[str, list[UsageTotal]] = defaultdict(list)
        for row in rows:
            people[row.user_id].append(row)
            models[row.model].append(row)
        return UsageReportOut(
            days=days,
            since=since,
            **_sums(rows),
            people=sorted(
                (_person(user_id, emails.get(user_id), mine) for user_id, mine in people.items()),
                key=lambda p: (-p.calls, p.name or "~"),
            ),
            models=sorted(
                (UsageModelOut(model=m, **_sums(mine)) for m, mine in models.items()),
                key=lambda m: (-m.calls, m.model),
            ),
        )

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


def _sums(rows: list[UsageTotal]) -> dict:
    costs = [r.cost for r in rows if r.cost is not None]
    return {
        "calls": sum(r.calls for r in rows),
        "input_tokens": sum(r.input_tokens for r in rows),
        "output_tokens": sum(r.output_tokens for r in rows),
        "cost_usd": round(float(sum(costs, Decimal(0))), 6) if costs else None,
    }


def _person(user_id: UUID | None, email: str | None, rows: list[UsageTotal]) -> UsagePersonOut:
    by_feature: dict[str, int] = defaultdict(int)
    for r in rows:
        by_feature[r.feature] += r.calls
    return UsagePersonOut(
        user_id=user_id,
        name=rows[0].display_name,
        email=email,
        **_sums(rows),
        by_feature=dict(sorted(by_feature.items(), key=lambda kv: (-kv[1], kv[0]))),
        last_used_at=max(r.last_at for r in rows),
    )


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
