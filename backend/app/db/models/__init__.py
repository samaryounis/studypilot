"""Import every model here so Alembic sees all tables on Base.metadata."""

from app.db.models.chat import ChatMessage, ChatThread
from app.db.models.content import Chunk, Material
from app.db.models.identity import Course, CourseMember, Profile
from app.db.models.quiz import Attempt, Question, Quiz, QuizItem

__all__ = [
    "Attempt",
    "ChatMessage",
    "ChatThread",
    "Chunk",
    "Course",
    "CourseMember",
    "Material",
    "Profile",
    "Question",
    "Quiz",
    "QuizItem",
]
