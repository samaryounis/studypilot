"""Wait until the database answers before migrations run.

Job: a free Supabase project hibernates when idle, and a direct Postgres
connection does not wake it (the pooler answers "connection to database not
available"). An HTTP request to the project does. So on start-up we poke
Supabase over HTTP, then retry `SELECT 1` until the database answers.
Why here: it runs once before `alembic upgrade head` in the container's
command, so migrations and the app start only against a live database.
If removed: after a hibernation the container crashes at the migration step.

Run with `python -m app.wake`.
"""

import asyncio
import logging
import time

import httpx
from sqlalchemy import text

from app.core.config import Settings, get_settings
from app.db.session import create_engine_from_settings

log = logging.getLogger("studypilot.wake")

WAIT_SEC = 240
RETRY_SEC = 5


async def poke_supabase(settings: Settings) -> None:
    """Send cheap HTTP requests that wake a hibernating Supabase project."""
    if not settings.supabase_url:
        return
    headers = {}
    if settings.supabase_secret_key:
        key = settings.supabase_secret_key.get_secret_value()
        headers = {"apikey": key, "Authorization": f"Bearer {key}"}
    base = settings.supabase_url.rstrip("/")
    async with httpx.AsyncClient(timeout=30) as client:
        for path in ("/auth/v1/health", "/storage/v1/bucket"):
            try:
                r = await client.get(base + path, headers=headers)
                log.info("wake: GET %s -> %s", path, r.status_code)
            except httpx.HTTPError as e:
                log.info("wake: GET %s failed: %s", path, type(e).__name__)


async def wait_for_database(settings: Settings, wait_sec: float = WAIT_SEC) -> bool:
    """Retry `SELECT 1` until it works or `wait_sec` passes. Returns success."""
    engine = create_engine_from_settings(settings)
    deadline = time.monotonic() + wait_sec
    attempt = 0
    try:
        while True:
            attempt += 1
            try:
                async with engine.connect() as conn:
                    await conn.execute(text("SELECT 1"))
                log.info("wake: database ready after %d attempt(s)", attempt)
                return True
            except Exception as e:  # any connection error means "not yet"
                if time.monotonic() >= deadline:
                    log.error("wake: database still unavailable: %s", e)
                    return False
                log.info("wake: database not ready (%s), retrying", type(e).__name__)
                if attempt % 6 == 0:
                    await poke_supabase(settings)
                await asyncio.sleep(RETRY_SEC)
    finally:
        await engine.dispose()


async def main() -> int:
    settings = get_settings()
    await poke_supabase(settings)
    return 0 if await wait_for_database(settings) else 1


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    raise SystemExit(asyncio.run(main()))
