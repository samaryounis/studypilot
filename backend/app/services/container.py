"""Builds repositories and services for one request, lazily. Routers, jobs and
(later) the agent all ask the container instead of wiring objects by hand."""

from functools import cached_property

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.embeddings import Embedder
from app.ai.llm import LLMClient
from app.ai.prompt_registry import PromptRegistry
from app.ai.rag.answerer import GroundedAnswerer
from app.ai.rag.retriever import HybridRetriever
from app.core.clock import Clock
from app.core.config import Settings
from app.ingestion.storage import StorageClient
from app.repositories.account_repo import AccountRepository
from app.repositories.chunk_repo import ChunkRepository
from app.repositories.course_repo import CourseRepository
from app.repositories.material_repo import MaterialRepository
from app.services.access_service import AccessService
from app.services.course_service import CourseService
from app.services.material_service import MaterialService
from app.services.profile_service import ProfileService
from app.services.search_service import SearchService


class ServiceContainer:
    def __init__(
        self,
        session: AsyncSession,
        settings: Settings,
        clock: Clock,
        embedder: Embedder,
        storage: StorageClient,
        llm: LLMClient,
    ):
        self.session = session
        self.settings = settings
        self.clock = clock
        self.embedder = embedder
        self.storage = storage
        self.llm = llm

    # Repositories
    @cached_property
    def accounts(self) -> AccountRepository:
        return AccountRepository(self.session)

    @cached_property
    def course_repo(self) -> CourseRepository:
        return CourseRepository(self.session)

    @cached_property
    def material_repo(self) -> MaterialRepository:
        return MaterialRepository(self.session)

    @cached_property
    def chunk_repo(self) -> ChunkRepository:
        return ChunkRepository(self.session)

    # L1
    @cached_property
    def access(self) -> AccessService:
        return AccessService(self.course_repo, self.accounts)

    # L2
    @cached_property
    def profile(self) -> ProfileService:
        return ProfileService(self.accounts)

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
        )

    # AI building blocks
    @cached_property
    def retriever(self) -> HybridRetriever:
        return HybridRetriever(self.chunk_repo, self.embedder)

    @cached_property
    def answerer(self) -> GroundedAnswerer:
        return GroundedAnswerer(
            self.retriever,
            self.llm,
            PromptRegistry(),
            min_similarity=self.settings.relevance_min_similarity,
            max_context_tokens=self.settings.context_max_tokens,
        )

    @cached_property
    def search(self) -> SearchService:
        return SearchService(self.retriever, self.answerer, self.access)
