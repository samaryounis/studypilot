"""Builds repositories and services for one request, lazily. Routers, jobs and
(later) the agent all ask the container instead of wiring objects by hand."""

from functools import cached_property

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.embeddings import Embedder
from app.ai.generators.answer_grader import AnswerGrader
from app.ai.generators.chat_summarizer import ChatSummarizer
from app.ai.generators.flashcard_generator import FlashcardGenerator
from app.ai.generators.planner_reader import PlannerReader
from app.ai.generators.question_generator import QuestionGenerator
from app.ai.llm import LLMClient
from app.ai.prompt_registry import PromptRegistry
from app.ai.rag.answerer import GroundedAnswerer
from app.ai.rag.retriever import HybridRetriever
from app.core.auth_admin import AuthAdmin, InMemoryAuthAdmin
from app.core.clock import Clock
from app.core.config import Settings
from app.ingestion.storage import StorageClient
from app.repositories.account_repo import AccountRepository
from app.repositories.allowed_user_repo import AllowedUserRepository
from app.repositories.attempt_repo import AttemptRepository
from app.repositories.chat_repo import ChatRepository
from app.repositories.chunk_repo import ChunkRepository
from app.repositories.course_repo import CourseRepository
from app.repositories.event_repo import EventRepository
from app.repositories.exam_repo import ExamRepository
from app.repositories.invite_repo import InviteRepository
from app.repositories.material_repo import MaterialRepository
from app.repositories.notes_repo import NotesRepository
from app.repositories.notification_repo import NotificationRepository
from app.repositories.past_paper_repo import PastPaperRepository
from app.repositories.plan_repo import PlanRepository
from app.repositories.question_repo import QuestionRepository
from app.repositories.quiz_repo import QuizRepository
from app.repositories.reminder_repo import ReminderRepository
from app.repositories.review_repo import ReviewRepository
from app.repositories.stats_repo import StatsRepository
from app.repositories.study_session_repo import StudySessionRepository
from app.repositories.summary_repo import SummaryRepository
from app.repositories.task_repo import TaskRepository
from app.repositories.topic_repo import TopicRepository
from app.repositories.usage_repo import UsageRepository
from app.services.access_service import AccessService
from app.services.admin_service import AdminService
from app.services.chat_service import ChatService
from app.services.course_service import CourseService
from app.services.event_service import EventService
from app.services.exam_service import ExamService
from app.services.grading_service import GradingService
from app.services.material_service import MaterialService
from app.services.notification_service import NotificationService
from app.services.past_paper_service import PastPaperService
from app.services.plan_service import PlanService
from app.services.planner_assistant import PlannerAssistant
from app.services.profile_service import ProfileService
from app.services.progress_service import ProgressService
from app.services.quiz_service import QuizService
from app.services.reminder_service import ReminderService
from app.services.review_service import ReviewService
from app.services.roadmap_service import RoadmapService
from app.services.search_service import SearchService
from app.services.signup_service import SignupService
from app.services.slides_assistant import SlidesAssistant
from app.services.stats_service import StatsService
from app.services.study_assistant import StudyAssistant
from app.services.study_session_service import StudySessionService
from app.services.summary_service import SummaryService
from app.services.task_service import TaskService
from app.services.usage_service import UsageService


class ServiceContainer:
    def __init__(
        self,
        session: AsyncSession,
        settings: Settings,
        clock: Clock,
        embedder: Embedder,
        storage: StorageClient,
        llm: LLMClient,
        auth_admin: AuthAdmin | None = None,
    ):
        self.session = session
        self.settings = settings
        self.clock = clock
        self.embedder = embedder
        self.storage = storage
        self.llm = llm
        self.auth_admin = auth_admin or InMemoryAuthAdmin()

    # Repositories
    @cached_property
    def accounts(self) -> AccountRepository:
        return AccountRepository(self.session)

    @cached_property
    def allowed_users(self) -> AllowedUserRepository:
        return AllowedUserRepository(self.session)

    @cached_property
    def course_repo(self) -> CourseRepository:
        return CourseRepository(self.session)

    @cached_property
    def material_repo(self) -> MaterialRepository:
        return MaterialRepository(self.session)

    @cached_property
    def chunk_repo(self) -> ChunkRepository:
        return ChunkRepository(self.session)

    @cached_property
    def question_repo(self) -> QuestionRepository:
        return QuestionRepository(self.session)

    @cached_property
    def quiz_repo(self) -> QuizRepository:
        return QuizRepository(self.session)

    @cached_property
    def chat_repo(self) -> ChatRepository:
        return ChatRepository(self.session)

    @cached_property
    def attempt_repo(self) -> AttemptRepository:
        return AttemptRepository(self.session)

    @cached_property
    def topic_repo(self) -> TopicRepository:
        return TopicRepository(self.session)

    @cached_property
    def exam_repo(self) -> ExamRepository:
        return ExamRepository(self.session)

    @cached_property
    def past_paper_repo(self) -> PastPaperRepository:
        return PastPaperRepository(self.session)

    @cached_property
    def plan_repo(self) -> PlanRepository:
        return PlanRepository(self.session)

    @cached_property
    def stats_repo(self) -> StatsRepository:
        return StatsRepository(self.session)

    @cached_property
    def invite_repo(self) -> InviteRepository:
        return InviteRepository(self.session)

    @cached_property
    def event_repo(self) -> EventRepository:
        return EventRepository(self.session)

    @cached_property
    def task_repo(self) -> TaskRepository:
        return TaskRepository(self.session)

    @cached_property
    def reminder_repo(self) -> ReminderRepository:
        return ReminderRepository(self.session)

    # L1
    @cached_property
    def usage(self) -> UsageService:
        return UsageService(
            self.chat_repo,
            self.quiz_repo,
            self.accounts,
            self.clock,
            question_limit=self.settings.daily_chat_limit,
            quiz_limit=self.settings.daily_quiz_limit,
            exams=self.exam_repo,
        )

    @cached_property
    def access(self) -> AccessService:
        return AccessService(self.course_repo, self.accounts, self.exam_repo, self.clock)

    @cached_property
    def notifications(self) -> NotificationService:
        return NotificationService(NotificationRepository(self.session), self.clock)

    @cached_property
    def grading(self) -> GradingService:
        return GradingService(AnswerGrader(self.llm, self.prompts))

    # L2
    @cached_property
    def profile(self) -> ProfileService:
        return ProfileService(
            self.accounts, self.allowed_users, self.auth_admin, self.storage, self.clock
        )

    @cached_property
    def progress(self) -> ProgressService:
        return ProgressService(self.attempt_repo, self.access, self.clock)

    @cached_property
    def events(self) -> EventService:
        return EventService(
            self.event_repo, self.reminder_repo, self.course_repo, self.access, self.clock
        )

    @cached_property
    def tasks(self) -> TaskService:
        return TaskService(
            self.task_repo, self.reminder_repo, self.course_repo, self.access, self.clock
        )

    @cached_property
    def reminders(self) -> ReminderService:
        return ReminderService(
            self.reminder_repo, self.event_repo, self.task_repo, self.notifications, self.clock
        )

    # L3
    @cached_property
    def courses(self) -> CourseService:
        return CourseService(self.course_repo, self.material_repo, self.access)

    @cached_property
    def materials(self) -> MaterialService:
        return MaterialService(
            self.material_repo,
            self.chunk_repo,
            self.access,
            self.storage,
            max_upload_bytes=self.settings.max_upload_mb * 1024 * 1024,
            notes=NotesRepository(self.session),
            clock=self.clock,
        )

    @cached_property
    def stats(self) -> StatsService:
        return StatsService(
            stats=self.stats_repo,
            attempts=self.attempt_repo,
            courses=self.course_repo,
            roadmap=self.roadmap,
            accounts=self.accounts,
            access=self.access,
            clock=self.clock,
            sessions=self.study_session_repo,
        )

    @cached_property
    def study_session_repo(self) -> StudySessionRepository:
        return StudySessionRepository(self.session)

    @cached_property
    def study_sessions(self) -> StudySessionService:
        return StudySessionService(
            sessions=self.study_session_repo,
            roadmap=self.roadmap,
            topics=self.topic_repo,
            quizzes=self.quizzes,
            quiz_repo=self.quiz_repo,
            attempts=self.attempt_repo,
            chunks=self.chunk_repo,
            materials=self.material_repo,
            retriever=self.retriever,
            clock=self.clock,
            min_similarity=self.settings.relevance_min_similarity,
        )

    @cached_property
    def roadmap(self) -> RoadmapService:
        return RoadmapService(
            self.topic_repo, self.attempt_repo, self.material_repo, self.access, self.clock
        )

    # AI building blocks
    @cached_property
    def plans(self) -> PlanService:
        return PlanService(
            plans=self.plan_repo,
            roadmap=self.roadmap,
            topics=self.topic_repo,
            events=self.event_repo,
            accounts=self.accounts,
            access=self.access,
            clock=self.clock,
        )

    @cached_property
    def prompts(self) -> PromptRegistry:
        return PromptRegistry()

    @cached_property
    def retriever(self) -> HybridRetriever:
        return HybridRetriever(self.chunk_repo, self.embedder)

    @cached_property
    def answerer(self) -> GroundedAnswerer:
        return GroundedAnswerer(
            self.retriever,
            self.llm,
            self.prompts,
            min_similarity=self.settings.relevance_min_similarity,
            max_context_tokens=self.settings.context_max_tokens,
        )

    @cached_property
    def search(self) -> SearchService:
        return SearchService(self.retriever, self.answerer, self.access)

    @cached_property
    def quizzes(self) -> QuizService:
        return QuizService(
            quizzes=self.quiz_repo,
            questions=self.question_repo,
            attempts=self.attempt_repo,
            materials=self.material_repo,
            chunks=self.chunk_repo,
            access=self.access,
            grading=self.grading,
            generator=QuestionGenerator(self.llm, self.prompts),
            clock=self.clock,
            reviews=self.reviews,
        )

    @cached_property
    def exams(self) -> ExamService:
        return ExamService(
            exams=self.exam_repo,
            topics=self.topic_repo,
            materials=self.material_repo,
            chunks=self.chunk_repo,
            attempts=self.attempt_repo,
            quizzes=self.quizzes,
            grading=self.grading,
            access=self.access,
            clock=self.clock,
            reviews=self.reviews,
            papers=self.past_paper_repo,
        )

    @cached_property
    def past_papers(self) -> PastPaperService:
        from app.jobs.past_papers import is_busy  # jobs import services: imported late

        return PastPaperService(
            papers=self.past_paper_repo,
            access=self.access,
            accounts=self.accounts,
            storage=self.storage,
            clock=self.clock,
            daily_limit=self.settings.daily_paper_limit,
            is_busy=is_busy,
        )

    @cached_property
    def reviews(self) -> ReviewService:
        return ReviewService(
            reviews=ReviewRepository(self.session),
            chunks=self.chunk_repo,
            materials=self.material_repo,
            accounts=self.accounts,
            courses=self.course_repo,
            access=self.access,
            generator=FlashcardGenerator(self.llm, self.prompts),
            clock=self.clock,
            daily_card_batches=self.settings.daily_flashcard_limit,
        )

    # L5
    @cached_property
    def planner_assistant(self) -> PlannerAssistant:
        return PlannerAssistant(
            PlannerReader(self.llm, self.prompts),
            self.events,
            self.tasks,
            self.course_repo,
            self.accounts,
            self.clock,
        )

    @cached_property
    def summaries(self) -> SummaryService:
        return SummaryService(
            SummaryRepository(self.session),
            ChatSummarizer(self.llm, self.prompts),
            self.events,
            self.tasks,
            self.course_repo,
            self.accounts,
            self.clock,
            daily_limit=self.settings.daily_summary_limit,
        )

    @cached_property
    def chat(self) -> ChatService:
        return ChatService(
            self.chat_repo,
            self.answerer,
            self.access,
            self.planner_assistant,
            self.study_assistant,
            self.slides_assistant,
        )

    @cached_property
    def slides_assistant(self) -> SlidesAssistant:
        return SlidesAssistant(
            self.retriever,
            self.material_repo,
            self.access,
            min_similarity=self.settings.slides_min_similarity,
        )

    @cached_property
    def study_assistant(self) -> StudyAssistant:
        return StudyAssistant(self.study_sessions, self.course_repo, self.usage)

    @cached_property
    def signup(self) -> SignupService:
        return SignupService(
            self.invite_repo,
            self.allowed_users,
            self.auth_admin,
            self.settings.admin_email_set,
            self.clock,
        )

    @cached_property
    def admin(self) -> AdminService:
        return AdminService(
            self.allowed_users,
            self.auth_admin,
            self.settings.admin_email_set,
            UsageRepository(self.session),
            self.accounts,
            self.clock,
        )
