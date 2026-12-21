"""Import every model here so Alembic sees all tables on Base.metadata."""

from app.db.models.chat import ChatMessage, ChatThread
from app.db.models.content import Chunk, Material
from app.db.models.identity import AllowedUser, Course, CourseMember, InviteCode, Profile
from app.db.models.notes import SlideAnnotation
from app.db.models.quiz import Attempt, Question, Quiz, QuizItem
from app.db.models.review import Flashcard, ReviewItem, ReviewLog
from app.db.models.roadmap import Topic, UserTopicProgress

__all__ = [
    "AllowedUser",
    "Attempt",
    "ChatMessage",
    "ChatThread",
    "Chunk",
    "Course",
    "Flashcard",
    "CourseMember",
    "InviteCode",
    "Material",
    "Profile",
    "Question",
    "Quiz",
    "QuizItem",
    "ReviewItem",
    "ReviewLog",
    "SlideAnnotation",
    "Topic",
    "UserTopicProgress",
]
