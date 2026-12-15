import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_missing_database_url_stops_startup(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_is_production():
    assert Settings(_env_file=None, database_url="x", app_env="production").is_production()
    assert not Settings(_env_file=None, database_url="x").is_production()


@pytest.mark.parametrize(
    "given",
    [
        "postgres://u:p@h:5432/db",
        "postgresql://u:p@h:5432/db",
        "postgresql+asyncpg://u:p@h:5432/db",
    ],
)
def test_database_url_gets_the_async_driver(given):
    settings = Settings(_env_file=None, database_url=given)
    assert settings.database_url == "postgresql+asyncpg://u:p@h:5432/db"


def test_gemini_needs_a_key(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    with pytest.raises(ValidationError, match="GOOGLE_API_KEY"):
        Settings(_env_file=None, database_url="x", llm_provider="gemini")
    with pytest.raises(ValidationError, match="GOOGLE_API_KEY"):
        Settings(_env_file=None, database_url="x", embedding_provider="gemini")


def test_fake_providers_need_no_key(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    settings = Settings(
        _env_file=None, database_url="x", llm_provider="fake", embedding_provider="fake"
    )
    assert settings.google_api_key is None


def test_key_is_hidden_when_printed():
    settings = Settings(_env_file=None, database_url="x", google_api_key="secret-value")
    assert "secret-value" not in repr(settings)
