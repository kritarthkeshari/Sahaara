"""Migrations match the models.

If someone changes a model but forgets to generate a migration, the database
built from migrations (what Railway runs) would differ from what the code
expects. This test fails in that case.
"""

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory

from app.db import engine
from app.models import Base
from tests.conftest import alembic_config


def test_database_after_migrations_matches_the_models(migrated_db):
    with engine.connect() as conn:
        differences = compare_metadata(MigrationContext.configure(conn), Base.metadata)

    assert differences == []


def test_migrations_form_a_single_line():
    # Two heads means two migrations branched from the same parent; deploys
    # would fail until they're merged.
    heads = ScriptDirectory.from_config(alembic_config()).get_heads()
    assert len(heads) == 1
