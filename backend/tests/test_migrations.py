"""Migrations match the models.

If someone changes a model but forgets to generate a migration, the database
built from migrations (what Railway runs) would differ from what the code
expects. This test fails in that case.
"""

import psycopg
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory

from app.config import get_settings
from app.db import engine
from app.models import Base
from tests.conftest import alembic_config


def test_database_after_migrations_matches_the_models(migrated_db):
    with engine.connect() as conn:
        differences = compare_metadata(MigrationContext.configure(conn), Base.metadata)

    assert differences == []


def test_every_migration_can_be_undone_and_done_again(monkeypatch):
    """Going back to an earlier release may need it (docs/runbook.md)."""
    own = engine.url.set(database="migrations_undo_test")  # not the one the other tests use
    with psycopg.connect(host=own.host, port=own.port or 5432, user=own.username,
                         password=own.password, dbname="postgres", autocommit=True) as server:
        server.execute(f"DROP DATABASE IF EXISTS {own.database}")
        server.execute(f"CREATE DATABASE {own.database}")
        try:
            # alembic/env.py asks the settings where the database is
            monkeypatch.setattr(get_settings(), "database_url",
                                own.render_as_string(hide_password=False))
            command.upgrade(alembic_config(), "head")
            command.downgrade(alembic_config(), "base")
            command.upgrade(alembic_config(), "head")
        finally:
            server.execute(f"DROP DATABASE {own.database} WITH (FORCE)")


def test_migrations_form_a_single_line():
    # Two heads means two migrations branched from the same parent; deploys
    # would fail until they're merged.
    heads = ScriptDirectory.from_config(alembic_config()).get_heads()
    assert len(heads) == 1
