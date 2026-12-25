"""a new result for AI calls: over_budget (not made, the day's budget was used up)

Written by hand: Alembic can't autogenerate adding an enum value.

Revision ID: a9e4c71b5d36
Revises: f3c9d05e7a18
Create Date: 2026-12-25 13:30:00
"""
from typing import Sequence, Union

from alembic import op


revision: str = 'a9e4c71b5d36'
down_revision: Union[str, None] = 'f3c9d05e7a18'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Postgres 12+ allows this inside the migration's transaction, as long as
    # the new value isn't used in the same transaction.
    op.execute("ALTER TYPE llm_call_status ADD VALUE IF NOT EXISTS 'over_budget'")


def downgrade() -> None:
    # Postgres can't remove one value from an enum: rebuild the type without it. The rows
    # with it say that a call was not made, so nothing about a real call is lost.
    op.execute("DELETE FROM llm_calls WHERE status = 'over_budget'")
    op.execute("ALTER TYPE llm_call_status RENAME TO llm_call_status_old")
    op.execute("CREATE TYPE llm_call_status AS ENUM ('ok', 'api_error', 'timeout', "
               "'invalid_output', 'refusal')")
    op.execute("ALTER TABLE llm_calls ALTER COLUMN status TYPE llm_call_status "
               "USING status::text::llm_call_status")
    op.execute("DROP TYPE llm_call_status_old")
