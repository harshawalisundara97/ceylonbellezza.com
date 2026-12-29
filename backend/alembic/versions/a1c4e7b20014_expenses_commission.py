"""expenses and stylist commission

Revision ID: a1c4e7b20014
Revises: a1c4e7b20013
Create Date: 2026-12-29

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c4e7b20014'
down_revision: Union[str, None] = 'a1c4e7b20013'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'expenses',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('salon_id', sa.UUID(), nullable=False),
        sa.Column('day', sa.Date(), nullable=False),
        sa.Column('category', sa.String(length=20), nullable=False),
        sa.Column('description', sa.String(length=200), nullable=False),
        sa.Column('amount', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.CheckConstraint('amount > 0', name='ck_expenses_amount'),
        sa.ForeignKeyConstraint(['salon_id'], ['salons.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_expenses_salon_day', 'expenses', ['salon_id', 'day'])
    percent, money = sa.Numeric(precision=5, scale=2), sa.Numeric(precision=12, scale=2)
    op.add_column('staff', sa.Column('commission_percent', percent, server_default='0', nullable=False))
    op.add_column('services', sa.Column('commission_percent', percent, nullable=True))
    op.add_column('sale_lines', sa.Column('commission', money, server_default='0', nullable=False))
    op.add_column('payments', sa.Column('commission', money, server_default='0', nullable=False))


def downgrade() -> None:
    op.drop_column('payments', 'commission')
    op.drop_column('sale_lines', 'commission')
    op.drop_column('services', 'commission_percent')
    op.drop_column('staff', 'commission_percent')
    op.drop_table('expenses')
