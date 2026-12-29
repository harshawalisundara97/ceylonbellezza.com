"""time off, salon phone, archived services and staff

Revision ID: a1c4e7b20007
Revises: a1c4e7b20006
Create Date: 2026-12-29

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c4e7b20007'
down_revision: Union[str, None] = 'a1c4e7b20006'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'time_off',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('salon_id', sa.UUID(), nullable=False),
        sa.Column('staff_id', sa.UUID(), nullable=True),
        sa.Column('first_day', sa.Date(), nullable=False),
        sa.Column('last_day', sa.Date(), nullable=True),
        sa.Column('start_time', sa.String(length=5), nullable=True),
        sa.Column('end_time', sa.String(length=5), nullable=True),
        sa.Column('note', sa.String(length=100), nullable=False),
        sa.ForeignKeyConstraint(['salon_id'], ['salons.id']),
        sa.ForeignKeyConstraint(['staff_id'], ['staff.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_time_off_salon_id', 'time_off', ['salon_id'])
    op.add_column('salons', sa.Column('phone', sa.String(length=30), nullable=False, server_default=''))
    op.add_column('services', sa.Column('archived', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column('staff', sa.Column('archived', sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    op.drop_column('staff', 'archived')
    op.drop_column('services', 'archived')
    op.drop_column('salons', 'phone')
    op.drop_table('time_off')
