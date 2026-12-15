"""Import every model here so Alembic sees all tables on Base.metadata."""

from app.db.models.content import Chunk, Material
from app.db.models.identity import Course, CourseMember, Profile

__all__ = ["Chunk", "Course", "CourseMember", "Material", "Profile"]
