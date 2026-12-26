"""Import every model here so Alembic sees all tables on Base.metadata."""

from app.db.models.chat import ChatMessage, ChatThread
from app.db.models.content import Chunk, Material
from app.db.models.exam import Exam, ExamItem
from app.db.models.groupchat import ChatImport, ChatSummary, ChatSummaryItem, ChatSummaryItemState
from app.db.models.identity import AllowedUser, Course, CourseMember, InviteCode, Profile
from app.db.models.notes import SlideAnnotation
from app.db.models.ops import LLMUsage
from app.db.models.past_paper import PastPaper
from app.db.models.plan import StudyPlan, StudyPlanItem
from app.db.models.planner import Event, Notification, Reminder, Task
from app.db.models.progress import StudySession, StudySessionSection, StudyTime
from app.db.models.quiz import Attempt, Question, Quiz, QuizItem
from app.db.models.review import Flashcard, ReviewItem, ReviewLog
from app.db.models.roadmap import Topic, UserTopicProgress

__all__ = [
    "AllowedUser",
    "ChatImport",
    "ChatSummary",
    "ChatSummaryItem",
    "ChatSummaryItemState",
    "Attempt",
    "ChatMessage",
    "ChatThread",
    "Chunk",
    "Course",
    "Event",
    "Exam",
    "ExamItem",
    "Flashcard",
    "CourseMember",
    "InviteCode",
    "LLMUsage",
    "Material",
    "Notification",
    "PastPaper",
    "Profile",
    "Question",
    "Quiz",
    "QuizItem",
    "Reminder",
    "StudyPlan",
    "StudyPlanItem",
    "StudySession",
    "StudySessionSection",
    "StudyTime",
    "ReviewItem",
    "ReviewLog",
    "SlideAnnotation",
    "Task",
    "Topic",
    "UserTopicProgress",
]
