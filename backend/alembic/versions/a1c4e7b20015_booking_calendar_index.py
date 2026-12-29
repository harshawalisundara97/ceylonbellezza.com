"""index for a salon's bookings by time

Revision ID: a1c4e7b20015
Revises: a1c4e7b20014
Create Date: 2026-12-29

"""
from typing import Sequence, Union

from alembic import op


revision: str = 'a1c4e7b20015'
down_revision: Union[str, None] = 'a1c4e7b20014'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index('ix_bookings_salon_scheduled', 'bookings', ['salon_id', 'scheduled_at'])
    op.drop_index('ix_bookings_salon_id', table_name='bookings')  # the new one starts with the same column


def downgrade() -> None:
    op.create_index('ix_bookings_salon_id', 'bookings', ['salon_id'])
    op.drop_index('ix_bookings_salon_scheduled', table_name='bookings')
