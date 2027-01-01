"""find a phone number's waiting bookings quickly

Revision ID: a1c4e7b20019
Revises: a1c4e7b20018
Create Date: 2027-01-01

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c4e7b20019'
down_revision: Union[str, None] = 'a1c4e7b20018'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        'ix_bookings_waiting_phone', 'bookings',
        [sa.text("right(regexp_replace(customer_phone, '[^0-9]', '', 'g'), 9)")],
        postgresql_where=sa.text("status = 'pending'"),
    )


def downgrade() -> None:
    op.drop_index('ix_bookings_waiting_phone', table_name='bookings')
