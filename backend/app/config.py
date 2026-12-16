"""App settings, read from environment variables.

Locally they come from the `.env` file (via docker compose). On Railway they come
from the service variables. Secrets never live in the code or the repo.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # "development", "test" or "production"
    app_env: str = "development"

    # Postgres connection string, for example
    # postgresql+psycopg://carebridge:carebridge@db:5432/carebridge
    database_url: str

    log_level: str = "INFO"

    # Where uploaded prescription files go in local development (gitignored).
    # Production will use Cloudflare R2 instead (S3-compatible).
    upload_dir: str = "uploads"
    max_upload_bytes: int = 10 * 1024 * 1024  # 10 MB

    # Reminders (S5, S7). A follow-up goes out this long after an unanswered
    # reminder; the dose becomes `unconfirmed` this long after the follow-up.
    follow_up_minutes: int = 60
    unconfirmed_after_minutes: int = 30
    # How messages are sent. "dry_run" records the send without contacting
    # anyone (until the WhatsApp Cloud API is connected).
    messaging_backend: str = "dry_run"


@lru_cache
def get_settings() -> Settings:
    """Read settings once and reuse them (cached)."""
    return Settings()
