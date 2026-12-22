"""Test setup: a real Postgres test database, migrated once per run, wiped
between tests."""

import os
from collections.abc import AsyncIterator

import pytest
from alembic import command
from alembic.config import Config
from dotenv import dotenv_values
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import Settings, get_settings
from app.main import create_app

_ENV = {**dotenv_values(".env"), **os.environ}
TEST_DATABASE_URL = _ENV.get("TEST_DATABASE_URL")


@pytest.fixture(scope="session")
def settings(tmp_path_factory) -> Settings:
    if not TEST_DATABASE_URL:
        pytest.exit("Set TEST_DATABASE_URL (see .env.example) to run the tests.", returncode=2)
    if TEST_DATABASE_URL == _ENV.get("DATABASE_URL"):
        pytest.exit("TEST_DATABASE_URL must differ from DATABASE_URL: tests wipe it.", returncode=2)
    return Settings(
        app_env="test",
        database_url=TEST_DATABASE_URL,
        storage_dir=str(tmp_path_factory.mktemp("uploads")),
        resume_ingestion_on_startup=False,
        prepare_questions=False,  # on only in the tests about it
        make_slide_views=False,  # likewise
        deliver_reminders=False,  # tests send them by hand, at a frozen time
        # Always offline in tests, whatever .env says: no key, no cost, repeatable.
        llm_provider="fake",
        embedding_provider="fake",
        relevance_min_similarity=0.35,
        auth_mode="dev",
    )


@pytest.fixture(scope="session")
def _migrated(settings: Settings) -> None:
    cfg = Config("alembic.ini")
    cfg.attributes["database_url"] = settings.database_url
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")


@pytest.fixture(autouse=True)
async def _clean_tables(request, settings: Settings) -> AsyncIterator[None]:
    yield
    if "_migrated" not in request.fixturenames:
        return
    engine = create_async_engine(settings.database_url)
    async with engine.begin() as conn:
        await conn.execute(text("TRUNCATE profiles, courses CASCADE"))
    await engine.dispose()


@pytest.fixture
async def client(settings: Settings, _migrated: None) -> AsyncIterator[AsyncClient]:
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as c:
            yield c
