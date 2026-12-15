"""All settings come from environment variables (or a local .env file).

The app refuses to start if a required variable is missing, instead of failing
mysteriously later.
"""

from functools import lru_cache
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
    storage_dir: str = "data/uploads"  # local disk in the MVP; Supabase Storage later
    max_upload_mb: int = 50
    resume_ingestion_on_startup: bool = True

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
    # Relevance gate: below this similarity AND no keyword hit => "not found".
    relevance_min_similarity: float = 0.35
    context_max_tokens: int = 6000

    # MVP single-user mode: every request acts as this user until real
    # sign-in (Supabase JWT) replaces it. Only api/deps.get_current_user reads these.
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
                return "postgresql+asyncpg://" + url[len(prefix) :]
        return url

    @model_validator(mode="after")
    def _key_for_real_providers(self):
        uses_gemini = "gemini" in (self.llm_provider, self.embedding_provider)
        if uses_gemini and not (self.google_api_key and self.google_api_key.get_secret_value()):
            raise ValueError("GOOGLE_API_KEY is required when a provider is 'gemini'.")
        return self

    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
