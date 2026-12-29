"""a record for each client of a salon

Revision ID: a1c4e7b20013
Revises: a1c4e7b20012
Create Date: 2026-12-29

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c4e7b20013'
down_revision: Union[str, None] = 'a1c4e7b20012'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'client_records',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('salon_id', sa.UUID(), nullable=False),
        sa.Column('name', sa.String(length=150), nullable=False),
        sa.Column('phone', sa.String(length=30), nullable=False),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('notes', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['salon_id'], ['salons.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_client_records_salon_id', 'client_records', ['salon_id'])
    op.create_table(
        'client_record_keys',
        sa.Column('salon_id', sa.UUID(), nullable=False),
        sa.Column('key', sa.String(length=255), nullable=False),
        sa.Column('record_id', sa.UUID(), nullable=False),
        sa.ForeignKeyConstraint(['record_id'], ['client_records.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['salon_id'], ['salons.id']),
        sa.PrimaryKeyConstraint('salon_id', 'key'),
    )
    op.create_index('ix_client_record_keys_record_id', 'client_record_keys', ['record_id'])
    op.add_column('bookings', sa.Column('client_record_id', sa.UUID(), nullable=True))
    op.create_foreign_key(
        'fk_bookings_client_record_id', 'bookings', 'client_records', ['client_record_id'], ['id'], ondelete='SET NULL'
    )
    op.create_index('ix_bookings_client_record_id', 'bookings', ['client_record_id'])
    # Bookings made before this get their record when the salon next opens its client list:
    # see attach_missing in app/client_records.py.


def downgrade() -> None:
    op.drop_constraint('fk_bookings_client_record_id', 'bookings', type_='foreignkey')
    op.drop_index('ix_bookings_client_record_id', table_name='bookings')
    op.drop_column('bookings', 'client_record_id')
    op.drop_table('client_record_keys')
    op.drop_table('client_records')
