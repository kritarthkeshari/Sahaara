"""chat assistant (S13): the chat_turns table and the chat_answer LLM purpose

Written by hand: Alembic can't autogenerate adding an enum value. The table
matches what autogenerate would write. chat_turns stores no question or reply
text, only who asked, when, and how it ended.

Revision ID: 7c3d9e2a4f10
Revises: 4b7e2c91d0a5
Create Date: 2026-12-20 12:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '7c3d9e2a4f10'
down_revision: Union[str, None] = '4b7e2c91d0a5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Postgres 12+ allows this inside the migration's transaction, as long as
    # the new value isn't used in the same transaction.
    op.execute("ALTER TYPE llm_purpose ADD VALUE IF NOT EXISTS 'chat_answer'")

    op.create_table('chat_turns',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('user_id', sa.UUID(), nullable=False),
    sa.Column('family_id', sa.UUID(), nullable=False),
    sa.Column('role', sa.String(length=10), nullable=False),
    sa.Column('kind', sa.String(length=20), nullable=False),
    sa.Column('guardrail', sa.String(length=30), nullable=True),
    sa.Column('model_calls', sa.SmallInteger(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'),
              nullable=False),
    sa.ForeignKeyConstraint(['family_id'], ['families.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_chat_turns_user_id'), 'chat_turns', ['user_id'], unique=False)
    op.create_index(op.f('ix_chat_turns_family_id'), 'chat_turns', ['family_id'], unique=False)
    op.create_index(op.f('ix_chat_turns_created_at'), 'chat_turns', ['created_at'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_chat_turns_created_at'), table_name='chat_turns')
    op.drop_index(op.f('ix_chat_turns_family_id'), table_name='chat_turns')
    op.drop_index(op.f('ix_chat_turns_user_id'), table_name='chat_turns')
    op.drop_table('chat_turns')

    # Postgres can't remove one value from an enum: rebuild the type without
    # 'chat_answer' (its call records are deleted first; they can't exist before).
    op.execute("DELETE FROM llm_calls WHERE purpose = 'chat_answer'")
    op.execute("ALTER TYPE llm_purpose RENAME TO llm_purpose_old")
    op.execute("CREATE TYPE llm_purpose AS ENUM ('intent_classify', 'rx_extract')")
    op.execute("ALTER TABLE llm_calls ALTER COLUMN purpose TYPE llm_purpose "
               "USING purpose::text::llm_purpose")
    op.execute("DROP TYPE llm_purpose_old")
