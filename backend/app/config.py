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


@lru_cache
def get_settings() -> Settings:
    """Read settings once and reuse them (cached)."""
    return Settings()
