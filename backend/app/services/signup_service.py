"""SignupService: making an account with the invite code, and managing that
code (Admin page).

Whoever has the shared link can sign up and use the app at once; the site
admin can change the code (the old link stops working) or turn sign-up off.
The account is made confirmed, so no email is sent: the free email sender
allows only a few emails an hour."""

import secrets
import string

from app.core.auth_admin import AuthAdmin, EmailTaken
from app.core.clock import Clock
from app.core.errors import Conflict, Forbidden, ValidationFailed
from app.core.types import CurrentUser
from app.repositories.allowed_user_repo import AllowedUserRepository
from app.repositories.invite_repo import InviteRepository
from app.schemas.access import InviteOut, SignupOut, SignupRequest

# No look-alike characters (0/O, 1/I/L): the code may be typed by hand.
_ALPHABET = "".join(c for c in string.ascii_uppercase + string.digits if c not in "0O1IL")
CODE_LENGTH = 10
BAD_CODE = "This invite code doesn't work. Ask for a new link."
HAS_ACCOUNT = "This email already has an account. Sign in, or use “Forgot your password?”."


def new_code() -> str:
    return "".join(secrets.choice(_ALPHABET) for _ in range(CODE_LENGTH))


class SignupService:
    def __init__(
        self,
        invites: InviteRepository,
        allowed: AllowedUserRepository,
        auth_admin: AuthAdmin,
        admin_emails: set[str],
        clock: Clock,
    ):
        self.invites = invites
        self.allowed = allowed
        self.auth_admin = auth_admin
        self.admin_emails = admin_emails
        self.clock = clock

    async def signup(self, req: SignupRequest) -> SignupOut:
        if not await self.invites.is_live(req.invite_code):
            raise ValidationFailed(BAD_CODE)
        if req.email in self.admin_emails or await self.allowed.is_allowed(req.email):
            raise Conflict(HAS_ACCOUNT)
        try:
            await self.auth_admin.create_account(req.email, req.password)
        except EmailTaken:
            # An account from before (access taken away): not ours to reopen.
            raise Conflict(HAS_ACCOUNT) from None
        await self.allowed.add(req.email, added_by=None)
        return SignupOut(email=req.email)

    # ---- Admin page ------------------------------------------------------

    async def invite(self, admin: CurrentUser) -> InviteOut:
        _require_admin(admin)
        live = await self.invites.live()
        return InviteOut(
            code=live.code if live else None, created_at=live.created_at if live else None
        )

    async def new_invite(self, admin: CurrentUser) -> InviteOut:
        """A fresh code; the old link stops working."""
        _require_admin(admin)
        now = self.clock.now()
        await self.invites.revoke_all(now)
        invite = await self.invites.add(new_code(), admin.id, now)
        return InviteOut(code=invite.code, created_at=invite.created_at)

    async def stop_invites(self, admin: CurrentUser) -> InviteOut:
        _require_admin(admin)
        await self.invites.revoke_all(self.clock.now())
        return InviteOut(code=None, created_at=None)


def _require_admin(user: CurrentUser) -> None:
    if not user.is_admin:
        raise Forbidden("Only the site admin can do this.")
