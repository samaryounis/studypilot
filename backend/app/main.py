"""Application factory. A factory (not a module-level app) so tests can build
an isolated app with their own settings."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.ai.embeddings import build_embedder
from app.ai.llm import build_llm
from app.ai.usage import MeteredEmbedder, UsageLog
from app.api.router import api_router
from app.core.auth_admin import (
    AuthAdmin,
    InMemoryAuthAdmin,
    SupabaseAuthAdmin,
    UnavailableAuthAdmin,
)
from app.core.clock import Clock
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.security import JWTVerifier
from app.db.session import create_engine_from_settings, create_session_factory, session_scope
from app.ingestion.pipeline import IngestionPipeline
from app.ingestion.storage import LocalStorage
from app.ingestion.supabase_storage import SupabaseStorage
from app.jobs.past_papers import resume_unfinished
from app.jobs.question_prep import prepare_questions
from app.jobs.reminders import reminder_loop
from app.repositories.material_repo import MaterialRepository


async def build_storage(settings: Settings):
    if settings.storage_provider == "supabase":
        storage = SupabaseStorage(
            settings.supabase_url,
            settings.supabase_secret_key.get_secret_value(),
            settings.storage_bucket,
        )
        await storage.ensure_bucket()
        return storage
    return LocalStorage(settings.storage_dir)


def build_auth_admin(settings: Settings) -> AuthAdmin:
    if settings.auth_mode == "dev":
        return InMemoryAuthAdmin()
    if settings.supabase_secret_key is None:
        return UnavailableAuthAdmin()  # the Admin page explains; sign-in still works
    return SupabaseAuthAdmin(settings.supabase_url, settings.supabase_secret_key.get_secret_value())


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_engine_from_settings(settings)
        app.state.session_factory = create_session_factory(engine)
        # The AI usage log writes on a few connections of its own: AI calls
        # wait for their row to be written, and on a busy moment the requests
        # making them could hold every connection of the main pool.
        usage_engine = create_engine_from_settings(settings, pool_size=1, max_overflow=2)
        usage_log = UsageLog(create_session_factory(usage_engine), settings.ai_prices)
        app.state.embedder = MeteredEmbedder(build_embedder(settings), usage_log)
        app.state.llm = build_llm(settings)
        app.state.llm.usage_sink = usage_log
        app.state.storage = await build_storage(settings)
        app.state.auth_admin = build_auth_admin(settings)
        app.state.jwt_verifier = (
            JWTVerifier(settings.supabase_url, settings.supabase_jwt_audience)
            if settings.auth_mode == "supabase"
            else None
        )
        app.state.settings = settings
        app.state.pipeline = IngestionPipeline(
            app.state.session_factory, app.state.storage, app.state.embedder, Clock()
        )
        resume = None
        if settings.resume_ingestion_on_startup:
            # In the background, so startup isn't delayed: finish uploads a
            # restart interrupted, then re-embed files from an older model.
            async def catch_up() -> None:
                await app.state.pipeline.resume_stuck()
                await app.state.pipeline.reembed_stale()
                # Files from before questions were written ahead (only writes
                # where a file is short, so usually no AI call at all).
                async with session_scope(app.state.session_factory) as session:
                    ready = await MaterialRepository(session).ready_ids()
                await prepare_questions(app, ready)
                await resume_unfinished(app)  # past papers a restart interrupted

            resume = asyncio.create_task(catch_up())
        reminders = asyncio.create_task(reminder_loop(app)) if settings.deliver_reminders else None
        yield
        for task in (resume, reminders):
            if task is not None and not task.done():
                task.cancel()
        if isinstance(app.state.auth_admin, SupabaseAuthAdmin):
            await app.state.auth_admin.aclose()
        if isinstance(app.state.storage, SupabaseStorage):
            await app.state.storage.aclose()
        await engine.dispose()
        await usage_engine.dispose()

    app = FastAPI(
        title="StudyPilot API",
        version=settings.app_version,
        lifespan=lifespan,
        docs_url=None if settings.is_production() else "/docs",
        redoc_url=None,
        openapi_url=None if settings.is_production() else "/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    app.include_router(api_router)
    return app
