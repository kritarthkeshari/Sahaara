"""Settings are read from environment variables, with safe defaults."""

import pydantic
import pytest

from app.config import Settings, get_settings


def test_reads_values_from_environment(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@host:5432/db")
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("LOG_LEVEL", "WARNING")

    settings = Settings(_env_file=None)

    assert settings.database_url == "postgresql+psycopg://u:p@host:5432/db"
    assert settings.app_env == "production"
    assert settings.log_level == "WARNING"


def test_defaults_when_optional_values_are_missing(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@host:5432/db")
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("LOG_LEVEL", raising=False)

    settings = Settings(_env_file=None)

    assert settings.app_env == "development"
    assert settings.log_level == "INFO"


@pytest.mark.parametrize("backend, on", [(None, False), ("chat", False), ("telegram", True),
                                         ("dry_run", True)])
def test_telegram_is_off_unless_it_is_switched_on(monkeypatch, backend, on):
    monkeypatch.delenv("MESSAGING_BACKEND", raising=False)
    if backend:
        monkeypatch.setenv("MESSAGING_BACKEND", backend)

    assert Settings(_env_file=None).telegram_on is on


def test_database_url_is_required(monkeypatch):
    # Failing loudly at start-up beats running against no database.
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(pydantic.ValidationError):
        Settings(_env_file=None)


def test_settings_are_read_once_and_reused():
    assert get_settings() is get_settings()
