"""Import every model here so Alembic sees all tables on Base.metadata."""

from app.db.models.identity import Profile

__all__ = ["Profile"]
