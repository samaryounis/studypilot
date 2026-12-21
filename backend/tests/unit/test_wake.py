from app.core.config import Settings
from app.wake import poke_supabase, wait_for_database


async def test_wait_for_database_succeeds_against_live_db(settings: Settings) -> None:
    assert await wait_for_database(settings, wait_sec=5)


async def test_wait_for_database_gives_up(settings: Settings) -> None:
    bad = settings.model_copy(
        update={"database_url": "postgresql+asyncpg://nobody:x@127.0.0.1:1/none"}
    )
    assert not await wait_for_database(bad, wait_sec=0)


async def test_poke_without_supabase_does_nothing(settings: Settings) -> None:
    await poke_supabase(settings.model_copy(update={"supabase_url": ""}))
