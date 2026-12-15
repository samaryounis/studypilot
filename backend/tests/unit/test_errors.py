from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.core.errors import NotFound, QuotaExceeded, register_exception_handlers


def _app_raising(exc: Exception) -> AsyncClient:
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/boom")
    async def boom():
        raise exc

    transport = ASGITransport(app=app, raise_app_exceptions=False)
    return AsyncClient(transport=transport, base_url="http://test")


async def test_app_error_becomes_the_standard_error_shape():
    response = await _app_raising(NotFound("Course not found")).get("/boom")
    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "message": "Course not found"}}


async def test_details_are_included_when_given():
    response = await _app_raising(QuotaExceeded("Daily limit", details={"limit": 30})).get("/boom")
    assert response.status_code == 429
    assert response.json()["error"]["details"] == {"limit": 30}


async def test_unexpected_errors_hide_internals():
    response = await _app_raising(RuntimeError("secret stack info")).get("/boom")
    assert response.status_code == 500
    assert "secret" not in response.text
    assert response.json()["error"]["code"] == "internal_error"
