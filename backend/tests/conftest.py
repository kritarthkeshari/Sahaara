"""Shared test fixtures.

`migrated_db`: brings the test database up to the latest migration, once per
test run (CI starts with an empty Postgres).

`db_session`: a database session inside a transaction that is rolled back after
the test, so tests never leave rows behind (the dev database stays clean).
Code under test that opens its own session via `app.db.SessionLocal` joins the
same transaction.

Tests use their own database: the DATABASE_URL database name plus "_test"
(for example `carebridge_test`), created on first use. Rows in the dev
database (demo data you clicked in) can't change test results, and tests can't
touch the dev data. This runs before any `app` import, so every engine and
Alembic itself see the test URL. The same goes for messaging and the LLM key:
tests always run with the dry-run gateway and no API keys.
"""

import os
from pathlib import Path

import psycopg
import pytest
from sqlalchemy.engine import make_url


def _use_test_database() -> str:
    url = make_url(os.environ["DATABASE_URL"])
    if not url.database.endswith("_test"):
        url = url.set(database=f"{url.database}_test")
    os.environ["DATABASE_URL"] = url.render_as_string(hide_password=False)
    return url.database


TEST_DB_NAME = _use_test_database()

# Tests never reach real services, whatever .env says: no Telegram sends and no
# Claude calls (both are faked in the tests that need them). Set before any
# `app` import, so the settings object is built with these values.
os.environ["MESSAGING_BACKEND"] = "dry_run"
os.environ["TELEGRAM_BOT_TOKEN"] = ""
os.environ["TELEGRAM_WEBHOOK_SECRET"] = ""
os.environ["ANTHROPIC_API_KEY"] = ""

from alembic import command  # noqa: E402  (must come after the URL switch)
from alembic.config import Config  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.db import engine  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parents[1]


def alembic_config() -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.attributes["configure_logger"] = False  # keep the app's logging setup
    return cfg


def create_test_database() -> None:
    """Create the test database if it doesn't exist yet (needs CREATEDB, which
    the local and CI Postgres user has)."""
    url = engine.url
    with psycopg.connect(host=url.host, port=url.port or 5432, user=url.username,
                         password=url.password, dbname="postgres", autocommit=True) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s",
                              (TEST_DB_NAME,)).fetchone()
        if not exists:
            conn.execute(f'CREATE DATABASE "{TEST_DB_NAME}"')


@pytest.fixture(scope="session", autouse=True)
def migrated_db():
    """Runs once per test run, before any test, so the test database always exists."""
    create_test_database()
    command.upgrade(alembic_config(), "head")


@pytest.fixture
def db_session(migrated_db, monkeypatch):
    connection = engine.connect()
    outer = connection.begin()
    # Commits inside the code under test become savepoints of the outer
    # transaction, which is rolled back at the end.
    test_sessionmaker = sessionmaker(
        bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    monkeypatch.setattr("app.db.SessionLocal", test_sessionmaker)
    session = test_sessionmaker()
    try:
        yield session
    finally:
        session.close()
        outer.rollback()
        connection.close()


@pytest.fixture
def client(db_session, tmp_path, monkeypatch):
    """An API client whose requests use the rolled-back test session, and whose
    uploads go to a temporary folder."""
    from fastapi.testclient import TestClient

    from app.config import get_settings
    from app.main import app

    monkeypatch.setattr(get_settings(), "upload_dir", str(tmp_path / "uploads"))
    return TestClient(app)


@pytest.fixture
def chat_mode(monkeypatch):
    """Telegram switched off, as the app runs now: messages go to its own chatbox (S19)."""
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "messaging_backend", "chat")


def as_user(phone: str) -> dict:
    """Headers for the local-development login stand-in (see app/auth.py)."""
    return {"X-Dev-User": phone}
