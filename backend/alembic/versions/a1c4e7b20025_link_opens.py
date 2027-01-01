"""count how often a salon's booking links are opened

Revision ID: a1c4e7b20025
Revises: a1c4e7b20024
Create Date: 2027-01-01

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c4e7b20025'
down_revision: Union[str, None] = 'a1c4e7b20024'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'link_opens',
        sa.Column('salon_id', sa.UUID(), nullable=False),
        sa.Column('day', sa.Date(), nullable=False),
        sa.Column('source', sa.String(length=20), nullable=False),
        sa.Column('count', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['salon_id'], ['salons.id']),
        sa.PrimaryKeyConstraint('salon_id', 'day', 'source'),
    )


def downgrade() -> None:
    op.drop_table('link_opens')
