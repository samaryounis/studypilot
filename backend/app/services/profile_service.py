from app.core.types import CurrentUser
from app.db.models import Profile
from app.repositories.account_repo import AccountRepository
from app.schemas.me import MeOut, MeUpdate


class ProfileService:
    """Account concerns (who am I, my settings), kept apart from learning."""

    def __init__(self, accounts: AccountRepository):
        self.accounts = accounts

    async def ensure_profile(self, user: CurrentUser, can_create_course: bool = False) -> Profile:
        """Create the profile row on first contact, else return it."""
        return await self.accounts.upsert_profile(
            user.id,
            display_name_default=user.email.split("@")[0],
            can_create_course=can_create_course,
        )

    async def get_me(self, user: CurrentUser) -> MeOut:
        return _to_me_out(await self.ensure_profile(user), user)

    async def update_me(self, user: CurrentUser, data: MeUpdate) -> MeOut:
        await self.ensure_profile(user)
        profile = await self.accounts.update_profile(user.id, data.model_dump(exclude_unset=True))
        return _to_me_out(profile, user)


def _to_me_out(profile: Profile, user: CurrentUser) -> MeOut:
    # email lives in the auth provider, not in profiles, so it comes from the user.
    fields = {
        name: getattr(profile, name)
        for name in MeOut.model_fields
        if name not in ("email", "is_admin")
    }
    return MeOut(email=user.email, is_admin=user.is_admin, **fields)
