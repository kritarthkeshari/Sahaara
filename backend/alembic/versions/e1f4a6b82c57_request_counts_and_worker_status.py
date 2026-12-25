"""hardening: request_counts and worker_status

Revision ID: e1f4a6b82c57
Revises: d2a7c4e18b36
Create Date: 2026-12-25 07:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = 'e1f4a6b82c57'
down_revision: Union[str, None] = 'd2a7c4e18b36'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('request_counts',
    sa.Column('hour', sa.DateTime(timezone=True), nullable=False),
    sa.Column('method', sa.String(length=10), nullable=False),
    sa.Column('route', sa.String(length=200), nullable=False),
    sa.Column('status', sa.Integer(), nullable=False),
    sa.Column('requests', sa.Integer(), nullable=False),
    sa.Column('slow', sa.Integer(), nullable=False),
    sa.Column('total_ms', sa.BigInteger(), nullable=False),
    sa.Column('max_ms', sa.Integer(), nullable=False),
    sa.PrimaryKeyConstraint('hour', 'method', 'route', 'status')
    )
    op.create_table('worker_status',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('last_tick_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('took_ms', sa.Integer(), nullable=False),
    sa.Column('failed_steps', postgresql.ARRAY(sa.String(length=30)), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )


def downgrade() -> None:
    op.drop_table('worker_status')
    op.drop_table('request_counts')
