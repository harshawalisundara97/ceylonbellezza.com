"""remember when an online booking was made

Revision ID: a1c4e7b20024
Revises: a1c4e7b20023
Create Date: 2027-01-01

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c4e7b20024'
down_revision: Union[str, None] = 'a1c4e7b20023'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Unknown for the bookings there are, so it stays empty.
    op.add_column('bookings', sa.Column('requested_at', sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column('bookings', 'requested_at')
