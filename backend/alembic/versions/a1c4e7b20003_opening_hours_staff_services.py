"""salon opening hours, and link existing stylists to their salon's services

Revision ID: a1c4e7b20003
Revises: a1c4e7b20002
Create Date: 2026-12-28

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c4e7b20003'
down_revision: Union[str, None] = 'a1c4e7b20002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'salon_hours',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('salon_id', sa.UUID(), nullable=False),
        sa.Column('day_of_week', sa.Integer(), nullable=False),
        sa.Column('start_time', sa.String(length=5), nullable=False),
        sa.Column('end_time', sa.String(length=5), nullable=False),
        sa.ForeignKeyConstraint(['salon_id'], ['salons.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('salon_id', 'day_of_week', name='uq_salon_hours_day'),
    )
    # Until now any stylist could be booked for anything. Keep that true for existing teams.
    op.execute(
        "INSERT INTO staff_services (staff_id, service_id) "
        "SELECT staff.id, services.id FROM staff JOIN services ON services.salon_id = staff.salon_id "
        "ON CONFLICT DO NOTHING"
    )


def downgrade() -> None:
    op.drop_table('salon_hours')
