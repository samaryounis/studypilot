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
