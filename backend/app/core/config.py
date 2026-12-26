"""All settings come from environment variables (or a local .env file).

The app refuses to start if a required variable is missing, instead of failing
mysteriously later.
"""

from functools import lru_cache
from typing import Literal
from uuid import UUID

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"  # development | test | production
    app_version: str = "0.1.0"

    # Required: no default, so a missing value stops the app at startup.
    database_url: str

    allowed_origins: list[str] = ["http://localhost:3000"]

    # Uploads and ingestion
    # "local" = a folder on this machine; "supabase" = Supabase Storage (deployed:
    # free hosts wipe their disk on restart).
    storage_provider: Literal["local", "supabase"] = "local"
    storage_dir: str = "data/uploads"
    storage_bucket: str = "materials"
    # Server-only Supabase secret (service role) key, used for Storage. Never
    # put it in the web app.
    supabase_secret_key: SecretStr | None = None
    max_upload_mb: int = 50
    resume_ingestion_on_startup: bool = True
    # Write questions ahead of time (after an upload and after each quiz), so
    # starting a quiz rarely waits for the AI.
    prepare_questions: bool = True
    # Send due reminders to the bell, checking every this many seconds.
    deliver_reminders: bool = True
    reminder_check_seconds: int = 60
    # Turn PowerPoint files into PDFs that show the real slides (LibreOffice).
    make_slide_views: bool = True

    # AI providers: "gemini" (real) or "fake" (offline: no key, no cost, for tests).
    embedding_provider: str = "fake"
    llm_provider: str = "fake"
    # Model names live here, not in code, because free tiers change often.
    # Flash-Lite for both by default: it answers in seconds on the free tier,
    # while bigger Flash models were often slow or overloaded when tested.
    llm_chat_model: str = "gemini-3.5-flash-lite"  # answers students read
    llm_bulk_model: str = "gemini-3.5-flash-lite"  # question writing and grading
    # Tried when the role's model is overloaded. A different model on purpose:
    # free-tier "high demand" errors hit one model at a time.
    llm_fallback_model: str = "gemini-3.1-flash-lite"
    embedding_model: str = "gemini-embedding-001"  # multilingual; changing it means re-embedding
    google_api_key: SecretStr | None = None
    llm_timeout_sec: int = 30
    llm_pages_timeout_sec: int = 120  # reading an exam paper's pages (P11)
    # For the cost column of the admin's AI usage page: US dollars per million
    # input and output tokens, per model as that page names it, e.g.
    # {"gemini-3.5-flash-lite": [0.1, 0.4]} (Google's price page). A model left
    # out shows no cost: right for the free tier.
    ai_prices: dict[str, tuple[float, float]] = {}
    # Relevance gate: below this similarity AND no keyword hit => "not found".
    relevance_min_similarity: float = 0.35
    # "Show me the slides about X" when no slide has her words: only slides at
    # least this similar are listed (no AI checks the list). Measured with
    # Gemini embeddings: slides on the topic 0.66-0.78, the rest of a course
    # 0.55-0.64.
    slides_min_similarity: float = 0.65
    context_max_tokens: int = 6000

    # Sign-in. "dev": no sign-in, every request acts as DEV_USER (local and
    # tests only; refused in production). "supabase": verify Supabase tokens.
    auth_mode: Literal["dev", "supabase"] = "dev"
    supabase_url: str = ""
    supabase_jwt_audience: str = "authenticated"
    # Site admins, comma-separated (e.g. "me@uni.edu"). They always have access
    # and see the Admin page, where they give other people access (stored in
    # the allowed_users table). Anyone else who signs in is refused.
    admin_emails: str = ""
    # Per person per day (their local day); site admins have no limit.
    daily_chat_limit: int = 100  # questions to the tutor
    daily_quiz_limit: int = 20  # quizzes started
    daily_flashcard_limit: int = 30  # "make flashcards" requests
    daily_summary_limit: int = 10  # group chat summaries
    daily_paper_limit: int = 5  # past exam papers uploaded (each is read by the AI)

    # Dev mode's user. Only api/deps.get_current_user reads these.
    dev_user_id: UUID = UUID("00000000-0000-0000-0000-000000000001")
    dev_user_email: str = "me@studypilot.local"

    @field_validator("database_url")
    @classmethod
    def _async_driver(cls, url: str) -> str:
        """Hosts (Supabase, Render) hand out postgres:// URLs; SQLAlchemy's
        async engine needs the driver named in the scheme."""
        url = url.strip()
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                url = "postgresql+asyncpg://" + url[len(prefix) :]
        # asyncpg spells libpq's "sslmode" as "ssl".
        return url.replace("sslmode=", "ssl=")

    @model_validator(mode="after")
    def _key_for_real_providers(self):
        uses_gemini = "gemini" in (self.llm_provider, self.embedding_provider)
        if uses_gemini and not (self.google_api_key and self.google_api_key.get_secret_value()):
            raise ValueError("GOOGLE_API_KEY is required when a provider is 'gemini'.")
        return self

    @model_validator(mode="after")
    def _real_sign_in_when_deployed(self):
        if self.is_production() and self.auth_mode != "supabase":
            raise ValueError("AUTH_MODE must be 'supabase' in production.")
        if self.storage_provider == "supabase" and not (
            self.supabase_url and self.supabase_secret_key
        ):
            raise ValueError(
                "SUPABASE_URL and SUPABASE_SECRET_KEY are required for Supabase storage."
            )
        if self.auth_mode == "supabase":
            if not self.supabase_url:
                raise ValueError("SUPABASE_URL is required when AUTH_MODE is 'supabase'.")
            if not self.admin_email_set:
                raise ValueError("ADMIN_EMAILS is required when AUTH_MODE is 'supabase'.")
        return self

    @property
    def admin_email_set(self) -> set[str]:
        return {e.strip().lower() for e in self.admin_emails.split(",") if e.strip()}

    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
