"""booking rules for each salon

Revision ID: a1c4e7b20022
Revises: a1c4e7b20021
Create Date: 2027-01-01

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c4e7b20022'
down_revision: Union[str, None] = 'a1c4e7b20021'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # The defaults are what was fixed for everyone before.
    op.add_column('salons', sa.Column('booking_notice_hours', sa.Integer(), server_default='0', nullable=False))
    op.add_column('salons', sa.Column('booking_days_ahead', sa.Integer(), server_default='90', nullable=False))
    op.add_column('salons', sa.Column('change_notice_hours', sa.Integer(), server_default='0', nullable=False))


def downgrade() -> None:
    op.drop_column('salons', 'change_notice_hours')
    op.drop_column('salons', 'booking_days_ahead')
    op.drop_column('salons', 'booking_notice_hours')
