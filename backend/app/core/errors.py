"""Errors the services raise. Services describe *what* went wrong; only the
handler below knows which HTTP status that maps to."""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


class AppError(Exception):
    code = "internal_error"
    status_code = 500

    def __init__(self, message: str = "", details: dict[str, Any] | None = None):
        self.message = message or self.code.replace("_", " ")
        self.details = details
        super().__init__(self.message)


class Unauthorized(AppError):
    code, status_code = "unauthorized", 401


class Forbidden(AppError):
    code, status_code = "forbidden", 403


class NotFound(AppError):
    code, status_code = "not_found", 404


class Conflict(AppError):
    code, status_code = "conflict", 409


class ValidationFailed(AppError):
    code, status_code = "validation_error", 422


class ExamRunning(AppError):
    """A mock exam on this course is running (details carry its exam_id)."""

    code, status_code = "exam_running", 409


class DeadlinePassed(AppError):
    code, status_code = "deadline_passed", 409


class RateLimited(AppError):
    code, status_code = "rate_limited", 429


class QuotaExceeded(AppError):
    code, status_code = "quota_exceeded", 429


class AIUnavailable(AppError):
    code, status_code = "ai_unavailable", 503


def error_body(code: str, message: str, details: dict[str, Any] | None = None) -> dict:
    error: dict[str, Any] = {"code": code, "message": message}
    if details:
        error["details"] = details
    return {"error": error}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code, content=error_body(exc.code, exc.message, exc.details)
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        details = {"errors": [{"loc": e["loc"], "msg": e["msg"]} for e in exc.errors()]}
        return JSONResponse(
            status_code=422, content=error_body("validation_error", "Invalid request", details)
        )

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error")
        return JSONResponse(
            status_code=500, content=error_body("internal_error", "Something went wrong")
        )
