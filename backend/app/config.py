"""App settings, read from environment variables.

Locally they come from the `.env` file (via docker compose). On Railway they come
from the service variables. Secrets never live in the code or the repo.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # hide_input_in_errors: a missing setting is named without printing the other values,
    # which include the secrets.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore",
                                      hide_input_in_errors=True)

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
    # SOS alarm (S12), Telegram only: an unacknowledged SOS is re-sent this often, at
    # most this many times (15 x 2 min = 30 minutes of repeats). In the app the alarm
    # itself keeps ringing, so there is nothing to re-send.
    sos_repeat_minutes: int = 2
    sos_max_repeats: int = 15
    # Medicine stock (S11): a low-stock alert when this many days or fewer are left.
    low_stock_days: int = 3
    # Daily limits per login, from midnight India time (services/limits.py).
    chat_daily_limit: int = 30  # typed messages that use the AI (S13)
    upload_daily_limit: int = 20  # photos and documents
    # The most all calls to Claude may cost in one day, in USD. After that nothing calls it
    # until midnight. The whole project has 5 USD, so it lasts 20 days at the very least.
    # None: no limit (the evals, which are started by hand).
    llm_daily_budget_usd: float | None = 0.25
    # Requests from one visitor in a minute (request_limits.py). An open page sends 14 to 29
    # (counted on 25 Dec 2026), and a family on one Wi-Fi has a few open.
    requests_per_minute: int = 600
    # How messages reach people:
    #   "chat"      the app's own chatbox (S19). Nothing leaves the app, and Telegram is
    #               switched off and hidden everywhere (user decision, 22 Dec 2026).
    #   "telegram"  the Telegram Bot API; needs the bot token below.
    #   "dry_run"   the Telegram path without contacting anyone (tests).
    messaging_backend: str = "chat"
    # Set by Railway: the commit this release was built from (shown by /api/v1/health).
    railway_git_commit_sha: str = ""
    # Development only: where the API's front page sends you (Vite's dev server).
    dashboard_url: str = "http://localhost:5173"
    # Telegram bot (from @BotFather). The token is a secret: .env locally, the
    # host's secret variables in production. The username builds Start links.
    telegram_bot_token: str = ""
    telegram_bot_username: str = ""
    # Telegram sends this back in a header on every webhook call; requests
    # without it are refused. Any long random string.
    telegram_webhook_secret: str = ""

    @property
    def is_development(self) -> bool:
        """Local development and tests. Anything else counts as production, also a word
        spelt wrong, so a mistake never leaves the live app with the relaxed rules."""
        return self.app_env in ("development", "test")

    @property
    def telegram_on(self) -> bool:
        """The one switch for Telegram. While it's off, messages go to the app's chatbox."""
        return self.messaging_backend != "chat"


@lru_cache
def get_settings() -> Settings:
    """Read settings once and reuse them (cached)."""
    return Settings()
