import logging

from app.core.auth_admin import AuthAdmin
from app.core.clock import Clock
from app.core.errors import Forbidden
from app.core.types import CurrentUser
from app.db.models import Profile
from app.ingestion.storage import StorageClient
from app.repositories.account_repo import AccountRepository, row_to_plain
from app.repositories.allowed_user_repo import AllowedUserRepository
from app.schemas.me import DataExportOut, MeOut, MeUpdate

logger = logging.getLogger(__name__)

SITE_ADMIN_STAYS = (
    "You're the site admin, so this account can't be deleted here. "
    "It's set on the server (ADMIN_EMAILS)."
)


class ProfileService:
    """Account concerns (who am I, my settings, my data), kept apart from learning."""

    def __init__(
        self,
        accounts: AccountRepository,
        allowed_users: AllowedUserRepository,
        auth_admin: AuthAdmin,
        storage: StorageClient,
        clock: Clock,
    ):
        self.accounts = accounts
        self.allowed_users = allowed_users
        self.auth_admin = auth_admin
        self.storage = storage
        self.clock = clock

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

    async def export_data(self, user: CurrentUser) -> DataExportOut:
        """Only this person's rows: everything is selected by their own id."""
        profile = await self.ensure_profile(user)
        return DataExportOut(
            exported_at=self.clock.now(),
            profile={"email": user.email, **row_to_plain(profile, {"can_create_course"})},
            data=await self.accounts.export_all(user.id),
        )

    async def delete_account(self, user: CurrentUser) -> None:
        """Delete the person's data, their access and their sign-in.

        Goes: everything personal (answers, quizzes, chats, tasks, progress...),
        the courses no one else is in (with their files), the allow-list entry
        (so they can sign up again with a new link) and the sign-in itself.
        Stays: courses shared with others, and their files.

        The sign-in is deleted after the data but before the request commits:
        if that fails, the request fails and nothing is deleted. A stored file
        that can't be deleted only costs space, so that never fails it."""
        if user.is_admin:
            raise Forbidden(SITE_ADMIN_STAYS)
        courses = await self.accounts.solo_course_ids(user.id)
        files = await self.accounts.stored_files(user.id, courses)
        await self.accounts.delete_personal_data(user.id, courses)
        await self.allowed_users.remove(user.email)
        await self.auth_admin.delete_account(user.id)
        for path in files:
            try:
                await self.storage.delete(path)
            except Exception:
                logger.exception("Could not delete stored file %s", path)
        logger.info("Account deleted: %s (%d courses, %d files)", user.id, len(courses), len(files))


def _to_me_out(profile: Profile, user: CurrentUser) -> MeOut:
    # email lives in the auth provider, not in profiles, so it comes from the user.
    fields = {
        name: getattr(profile, name)
        for name in MeOut.model_fields
        if name not in ("email", "is_admin")
    }
    return MeOut(email=user.email, is_admin=user.is_admin, **fields)
