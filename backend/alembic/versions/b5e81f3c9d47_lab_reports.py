"""lab reports (S14): the lab_reports and lab_results tables, and the lab_extract LLM purpose

Written by hand: Alembic can't autogenerate adding an enum value. The tables
match what autogenerate would write (test_migrations checks this).

Revision ID: b5e81f3c9d47
Revises: 7c3d9e2a4f10
Create Date: 2026-12-20 18:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = 'b5e81f3c9d47'
down_revision: Union[str, None] = '7c3d9e2a4f10'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Postgres 12+ allows this inside the migration's transaction, as long as
    # the new value isn't used in the same transaction.
    op.execute("ALTER TYPE llm_purpose ADD VALUE IF NOT EXISTS 'lab_extract'")

    op.create_table('lab_reports',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('parent_id', sa.UUID(), nullable=False),
    sa.Column('uploaded_by', sa.UUID(), nullable=False),
    sa.Column('kind', sa.Enum('lab_report', 'other', name='lab_report_kind'), nullable=False),
    sa.Column('file_name', sa.String(length=120), nullable=False),
    sa.Column('file_key', sa.String(length=200), nullable=False),
    sa.Column('mime_type', sa.String(length=50), nullable=False),
    sa.Column('status', sa.Enum('uploaded', 'extracting', 'needs_review', 'approved', 'rejected',
                                'failed', 'stored', name='lab_report_status'), nullable=False),
    sa.Column('extracted_json', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('approved_json', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('prompt_version', sa.String(length=20), nullable=True),
    sa.Column('approved_by', sa.UUID(), nullable=True),
    sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'),
              nullable=False),
    sa.ForeignKeyConstraint(['approved_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['parent_id'], ['parents.id'], ),
    sa.ForeignKeyConstraint(['uploaded_by'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_lab_reports_parent_id'), 'lab_reports', ['parent_id'], unique=False)
    op.create_index(op.f('ix_lab_reports_status'), 'lab_reports', ['status'], unique=False)

    op.create_table('lab_results',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('parent_id', sa.UUID(), nullable=False),
    sa.Column('report_id', sa.UUID(), nullable=False),
    sa.Column('test_key', sa.String(length=30), nullable=False),
    sa.Column('value', sa.Numeric(precision=10, scale=3), nullable=False),
    sa.Column('unit', sa.String(length=20), nullable=False),
    sa.Column('ref_low', sa.Numeric(precision=10, scale=3), nullable=True),
    sa.Column('ref_high', sa.Numeric(precision=10, scale=3), nullable=True),
    sa.Column('collected_on', sa.Date(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'),
              nullable=False),
    sa.ForeignKeyConstraint(['parent_id'], ['parents.id'], ),
    sa.ForeignKeyConstraint(['report_id'], ['lab_reports.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('parent_id', 'test_key', 'collected_on',
                        name='uq_lab_results_test_per_day')
    )
    op.create_index(op.f('ix_lab_results_report_id'), 'lab_results', ['report_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_lab_results_report_id'), table_name='lab_results')
    op.drop_table('lab_results')
    op.drop_index(op.f('ix_lab_reports_status'), table_name='lab_reports')
    op.drop_index(op.f('ix_lab_reports_parent_id'), table_name='lab_reports')
    op.drop_table('lab_reports')
    sa.Enum(name='lab_report_status').drop(op.get_bind(), checkfirst=True)
    sa.Enum(name='lab_report_kind').drop(op.get_bind(), checkfirst=True)

    # Postgres can't remove one value from an enum: rebuild the type without
    # 'lab_extract' (its call records are deleted first; they can't exist before).
    op.execute("DELETE FROM llm_calls WHERE purpose = 'lab_extract'")
    op.execute("ALTER TYPE llm_purpose RENAME TO llm_purpose_old")
    op.execute("CREATE TYPE llm_purpose AS ENUM ('intent_classify', 'rx_extract', "
               "'chat_answer')")
    op.execute("ALTER TABLE llm_calls ALTER COLUMN purpose TYPE llm_purpose "
               "USING purpose::text::llm_purpose")
    op.execute("DROP TYPE llm_purpose_old")
