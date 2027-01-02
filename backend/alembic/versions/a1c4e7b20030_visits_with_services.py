"""a visit holds services, each with its own price, time and stylist

Revision ID: a1c4e7b20030
Revises: a1c4e7b20029
Create Date: 2027-01-02

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c4e7b20030'
down_revision: Union[str, None] = 'a1c4e7b20029'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'booking_services',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('salon_id', sa.UUID(), nullable=False),
        sa.Column('booking_id', sa.UUID(), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.Column('service_id', sa.UUID(), nullable=False),
        sa.Column('staff_id', sa.UUID(), nullable=True),
        sa.Column('starts_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('ends_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('price', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.ForeignKeyConstraint(['salon_id'], ['salons.id']),
        sa.ForeignKeyConstraint(['booking_id'], ['bookings.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['service_id'], ['services.id']),
        sa.ForeignKeyConstraint(['staff_id'], ['staff.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('booking_id', 'position', name='uq_booking_services_position'),
    )
    # Every booking so far is a visit with one service.
    op.execute("""
        INSERT INTO booking_services (id, salon_id, booking_id, position, service_id, staff_id, starts_at, ends_at, price)
        SELECT gen_random_uuid(), salon_id, id, 0, service_id, staff_id, scheduled_at, ends_at, price FROM bookings
    """)
    op.create_index('ix_booking_services_salon_starts', 'booking_services', ['salon_id', 'starts_at'])
    op.create_index('ix_booking_services_staff', 'booking_services', ['staff_id', 'starts_at'])
    op.create_index('ix_booking_services_service', 'booking_services', ['service_id'])


def downgrade() -> None:
    # The booking keeps its first service and stylist, the whole time and the whole price.
    op.drop_table('booking_services')
