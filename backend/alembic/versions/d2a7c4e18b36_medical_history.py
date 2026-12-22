"""medical history (S15): history_entries, health_profiles, and why/since-when on medicines

Revision ID: d2a7c4e18b36
Revises: b5e81f3c9d47
Create Date: 2026-12-22 10:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd2a7c4e18b36'
down_revision: Union[str, None] = 'b5e81f3c9d47'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('history_entries',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('parent_id', sa.UUID(), nullable=False),
    sa.Column('kind', sa.Enum('condition', 'allergy', 'surgery', 'past_medicine',
                              name='history_kind'), nullable=False),
    sa.Column('title', sa.String(length=120), nullable=False),
    sa.Column('since', sa.String(length=10), nullable=True),
    sa.Column('until', sa.String(length=10), nullable=True),
    sa.Column('details', sa.Text(), nullable=True),
    sa.Column('created_by', sa.UUID(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'),
              nullable=False),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['parent_id'], ['parents.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_history_entries_parent_id'), 'history_entries', ['parent_id'],
                    unique=False)

    op.create_table('health_profiles',
    sa.Column('parent_id', sa.UUID(), nullable=False),
    sa.Column('blood_group', sa.String(length=3), nullable=True),
    sa.Column('birth_year', sa.Integer(), nullable=True),
    sa.Column('doctor_name', sa.String(length=100), nullable=True),
    sa.Column('doctor_phone', sa.String(length=20), nullable=True),
    sa.Column('hospital', sa.String(length=150), nullable=True),
    sa.Column('care_notes', sa.Text(), nullable=True),
    sa.Column('updated_by', sa.UUID(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'),
              nullable=False),
    sa.ForeignKeyConstraint(['parent_id'], ['parents.id'], ),
    sa.ForeignKeyConstraint(['updated_by'], ['users.id'], ),
    sa.PrimaryKeyConstraint('parent_id')
    )

    op.add_column('medicines', sa.Column('taking_since', sa.String(length=10), nullable=True))
    op.add_column('medicines', sa.Column('condition_id', sa.UUID(), nullable=True))
    op.create_foreign_key('fk_medicines_condition', 'medicines', 'history_entries',
                          ['condition_id'], ['id'], ondelete='SET NULL')


def downgrade() -> None:
    op.drop_constraint('fk_medicines_condition', 'medicines', type_='foreignkey')
    op.drop_column('medicines', 'condition_id')
    op.drop_column('medicines', 'taking_since')
    op.drop_table('health_profiles')
    op.drop_index(op.f('ix_history_entries_parent_id'), table_name='history_entries')
    op.drop_table('history_entries')
    sa.Enum(name='history_kind').drop(op.get_bind(), checkfirst=True)
