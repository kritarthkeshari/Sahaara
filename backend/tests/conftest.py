"""Shared test fixtures.

`migrated_db`: brings the test database up to the latest migration, once per
test run (CI starts with an empty Postgres).

`db_session`: a database session inside a transaction that is rolled back after
the test, so tests never leave rows behind (the dev database stays clean).
Code under test that opens its own session via `app.db.SessionLocal` joins the
same transaction.
"""

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.orm import sessionmaker

from app.db import engine

BACKEND_DIR = Path(__file__).resolve().parents[1]


def alembic_config() -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.attributes["configure_logger"] = False  # keep the app's logging setup
    return cfg


@pytest.fixture(scope="session")
def migrated_db():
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
