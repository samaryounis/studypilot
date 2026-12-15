"""All settings come from environment variables (or a local .env file).

The app refuses to start if a required variable is missing, instead of failing
mysteriously later.
"""

from functools import lru_cache
from uuid import UUID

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

    # AI. "fake" = offline HashingEmbedder (no key, no cost, keyword-level quality).
    embedding_provider: str = "fake"
    # "fake" = offline ExtractiveFakeLLM (copies the top source's first sentence).
    llm_provider: str = "fake"
    # Relevance gate: below this similarity AND no keyword hit => "not found".
    relevance_min_similarity: float = 0.35
    context_max_tokens: int = 6000

    # MVP single-user mode: every request acts as this user until real
    # sign-in (Supabase JWT) replaces it. Only api/deps.get_current_user reads these.
    dev_user_id: UUID = UUID("00000000-0000-0000-0000-000000000001")
    dev_user_email: str = "me@studypilot.local"

    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
