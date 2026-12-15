"""Entry point for background ingestion. BackgroundTasks run after the request's
transaction has closed, so the pipeline opens its own sessions (plan §19.6)."""

from uuid import UUID

from fastapi import FastAPI


async def run_ingestion(app: FastAPI, material_id: UUID) -> None:
    await app.state.pipeline.run(material_id)
