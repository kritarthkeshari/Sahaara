"""hardening: when a photo's reading started, and how often it was tried

Revision ID: f3c9d05e7a18
Revises: e1f4a6b82c57
Create Date: 2026-12-25 08:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f3c9d05e7a18'
down_revision: Union[str, None] = 'e1f4a6b82c57'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    for table in ('prescriptions', 'lab_reports'):
        op.add_column(table, sa.Column('read_started_at', sa.DateTime(timezone=True),
                                       nullable=True))
        op.add_column(table, sa.Column('read_attempts', sa.Integer(), server_default='0',
                                       nullable=False))


def downgrade() -> None:
    for table in ('lab_reports', 'prescriptions'):
        op.drop_column(table, 'read_attempts')
        op.drop_column(table, 'read_started_at')
