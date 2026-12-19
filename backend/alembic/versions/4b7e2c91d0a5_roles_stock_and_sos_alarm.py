"""roles (caregiver, parent login), medicine stock, dose confirmation and the SOS alarm

Written by hand: Alembic can't autogenerate the enum changes (renaming a value,
adding one). Everything else matches what autogenerate would write.

Revision ID: 4b7e2c91d0a5
Revises: 21215c803621
Create Date: 2026-12-19 12:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '4b7e2c91d0a5'
down_revision: Union[str, None] = '21215c803621'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # The "helper" role becomes "caregiver": same rows, new name (v2 scope, S10).
    op.execute("ALTER TYPE member_role RENAME VALUE 'helper' TO 'caregiver'")
    # A new alert kind. Postgres 12+ allows this inside the migration's
    # transaction, as long as the new value isn't used in the same transaction.
    op.execute("ALTER TYPE alert_kind ADD VALUE IF NOT EXISTS 'low_stock'")

    # A parent's own login (S10).
    op.add_column('parents', sa.Column('user_id', sa.UUID(), nullable=True))
    op.create_index(op.f('ix_parents_user_id'), 'parents', ['user_id'], unique=False)
    op.create_foreign_key(None, 'parents', 'users', ['user_id'], ['id'])

    # Medicine stock ledger (S11).
    op.create_table('stock_entries',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('medicine_id', sa.UUID(), nullable=False),
    sa.Column('change', sa.Numeric(precision=7, scale=2), nullable=False),
    sa.Column('reason', sa.Enum('refill', 'count', 'dose_taken', name='stock_reason'),
              nullable=False),
    sa.Column('dose_event_id', sa.UUID(), nullable=True),
    sa.Column('created_by', sa.UUID(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'),
              nullable=False),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['dose_event_id'], ['dose_events.id'], ),
    sa.ForeignKeyConstraint(['medicine_id'], ['medicines.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('dose_event_id', name='uq_stock_entries_dose_event')
    )
    op.create_index(op.f('ix_stock_entries_medicine_id'), 'stock_entries', ['medicine_id'],
                    unique=False)

    # Who confirmed a dose, and how.
    op.add_column('dose_events', sa.Column('confirmed_via', sa.String(length=20), nullable=True))
    op.add_column('dose_events', sa.Column('confirmed_by', sa.UUID(), nullable=True))
    op.create_foreign_key(None, 'dose_events', 'users', ['confirmed_by'], ['id'])

    # The SOS alarm (S12): who acknowledged, how it ended, and the repeats.
    op.add_column('alerts', sa.Column('acknowledged_member_id', sa.UUID(), nullable=True))
    op.create_foreign_key(None, 'alerts', 'family_members', ['acknowledged_member_id'], ['id'])
    op.add_column('alerts', sa.Column('resolution', sa.String(length=20), nullable=True))
    op.add_column('alerts', sa.Column('notify_count', sa.Integer(), server_default=sa.text('0'),
                                      nullable=False))
    op.add_column('alerts', sa.Column('last_notified_at', sa.DateTime(timezone=True),
                                      nullable=True))

    # Which alert a message was about.
    op.add_column('outbound_messages', sa.Column('alert_id', sa.UUID(), nullable=True))
    op.create_index(op.f('ix_outbound_messages_alert_id'), 'outbound_messages', ['alert_id'],
                    unique=False)
    op.create_foreign_key(None, 'outbound_messages', 'alerts', ['alert_id'], ['id'])


def downgrade() -> None:
    # Dropping a column also drops its foreign key and index.
    op.drop_column('outbound_messages', 'alert_id')
    op.drop_column('alerts', 'last_notified_at')
    op.drop_column('alerts', 'notify_count')
    op.drop_column('alerts', 'resolution')
    op.drop_column('alerts', 'acknowledged_member_id')
    op.drop_column('dose_events', 'confirmed_by')
    op.drop_column('dose_events', 'confirmed_via')
    op.drop_index(op.f('ix_stock_entries_medicine_id'), table_name='stock_entries')
    op.drop_table('stock_entries')
    sa.Enum(name="stock_reason").drop(op.get_bind(), checkfirst=True)
    op.drop_column('parents', 'user_id')

    # Postgres can't remove one value from an enum: rebuild the type without
    # 'low_stock' (low-stock alerts are deleted first; they can't exist before).
    op.execute("DELETE FROM alerts WHERE kind = 'low_stock'")
    op.execute("ALTER TYPE alert_kind RENAME TO alert_kind_old")
    op.execute("CREATE TYPE alert_kind AS ENUM ('missed_dose', 'sos', 'unknown_reply')")
    op.execute("ALTER TABLE alerts ALTER COLUMN kind TYPE alert_kind "
               "USING kind::text::alert_kind")
    op.execute("DROP TYPE alert_kind_old")
    op.execute("ALTER TYPE member_role RENAME VALUE 'caregiver' TO 'helper'")
