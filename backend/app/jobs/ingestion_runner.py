"""Entry point for background ingestion. BackgroundTasks run after the request's
transaction has closed, so the pipeline opens its own sessions (plan §19.6)."""

from uuid import UUID

from fastapi import FastAPI

from app.jobs.question_prep import prepare_questions
from app.jobs.roadmap_builder import build_roadmaps
from app.jobs.slide_view import prepare_views


async def run_ingestion(app: FastAPI, material_id: UUID) -> None:
    await app.state.pipeline.run(material_id)
    # Its roadmap topics first (one quick AI call), then the questions, then
    # the PDF that shows a PowerPoint file's real slides (no AI, but slow).
    await build_roadmaps(app, [material_id])
    # Once the file is ready: a starter set of questions, so the first quiz
    # on it doesn't wait for the AI. Skipped if processing failed.
    await prepare_questions(app, [material_id])
    await prepare_views(app, [material_id])
