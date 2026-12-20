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
    # SOS alarm (S12): an unacknowledged SOS is re-sent on Telegram this often,
    # at most this many times (15 x 2 min = 30 minutes of repeats).
    sos_repeat_minutes: int = 2
    sos_max_repeats: int = 15
    # Medicine stock (S11): a low-stock alert when this many days or fewer are left.
    low_stock_days: int = 3
    # Chat assistant (S13): questions per login per day (India time), then 429.
    chat_daily_limit: int = 30
    # How messages are sent: "telegram" (the Telegram Bot API) or "dry_run"
    # (records the send without contacting anyone; tests and no-token setups).
    messaging_backend: str = "dry_run"
    # Development only: where the API's front page sends you (Vite's dev server).
    dashboard_url: str = "http://localhost:5173"
    # Telegram bot (from @BotFather). The token is a secret: .env locally, the
    # host's secret variables in production. The username builds Start links.
    telegram_bot_token: str = ""
    telegram_bot_username: str = ""
    # Telegram sends this back in a header on every webhook call; requests
    # without it are refused. Any long random string.
    telegram_webhook_secret: str = ""


@lru_cache
def get_settings() -> Settings:
    """Read settings once and reuse them (cached)."""
    return Settings()
