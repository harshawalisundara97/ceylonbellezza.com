"""let a salon confirm online bookings automatically

Revision ID: a1c4e7b20023
Revises: a1c4e7b20022
Create Date: 2027-01-01

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c4e7b20023'
down_revision: Union[str, None] = 'a1c4e7b20022'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PHONE_DIGITS = "right(regexp_replace(customer_phone, '[^0-9]', '', 'g'), 9)"


def upgrade() -> None:
    op.add_column('salons', sa.Column('confirms_automatically', sa.Boolean(), server_default=sa.text('false'), nullable=False))
    op.add_column('bookings', sa.Column('confirmed_automatically', sa.Boolean(), server_default=sa.text('false'), nullable=False))
    op.create_index(
        'ix_bookings_unseen_phone', 'bookings', [sa.text(PHONE_DIGITS)],
        postgresql_where=sa.text("(status = 'pending' OR (status = 'confirmed' AND confirmed_automatically))"),
    )
    op.drop_index('ix_bookings_waiting_phone', table_name='bookings')


def downgrade() -> None:
    op.create_index(
        'ix_bookings_waiting_phone', 'bookings', [sa.text(PHONE_DIGITS)], postgresql_where=sa.text("status = 'pending'")
    )
    op.drop_index('ix_bookings_unseen_phone', table_name='bookings')
    op.drop_column('bookings', 'confirmed_automatically')
    op.drop_column('salons', 'confirms_automatically')
