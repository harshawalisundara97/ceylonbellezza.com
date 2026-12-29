"""store when a booking ends, and let cancelled bookings free their slot

Revision ID: a1c4e7b20001
Revises: 7e0680c5dc8b
Create Date: 2026-12-27

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c4e7b20001'
down_revision: Union[str, None] = '7e0680c5dc8b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('bookings', sa.Column('ends_at', sa.DateTime(timezone=True), nullable=True))
    # The length at booking time was never stored, so today's length is the best available.
    op.execute(
        "UPDATE bookings SET ends_at = bookings.scheduled_at + make_interval(mins => services.duration_minutes) "
        "FROM services WHERE services.id = bookings.service_id"
    )
    op.alter_column('bookings', 'ends_at', nullable=False)
    op.drop_constraint('uq_booking_staff_slot', 'bookings', type_='unique')
    op.create_index(
        'uq_booking_active_staff_slot', 'bookings', ['staff_id', 'scheduled_at'],
        unique=True, postgresql_where=sa.text("status <> 'cancelled'"),
    )


def downgrade() -> None:
    # The old rule allows one booking for each stylist and time, cancelled ones included. Where a cancelled time was
    # booked again, the cancelled booking loses its stylist so that every booking can stay.
    op.execute("""
        UPDATE bookings SET staff_id = NULL
        WHERE status = 'cancelled' AND EXISTS (
            SELECT 1 FROM bookings other
            WHERE other.staff_id = bookings.staff_id AND other.scheduled_at = bookings.scheduled_at
            AND other.id <> bookings.id AND (other.status <> 'cancelled' OR other.id < bookings.id)
        )
    """)
    op.create_unique_constraint('uq_booking_staff_slot', 'bookings', ['staff_id', 'scheduled_at'])
    op.drop_index('uq_booking_active_staff_slot', table_name='bookings')
    op.drop_column('bookings', 'ends_at')
