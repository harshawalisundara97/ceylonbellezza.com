"""open and close the cash drawer

Revision ID: a1c4e7b20027
Revises: a1c4e7b20026
Create Date: 2027-01-01

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c4e7b20027'
down_revision: Union[str, None] = 'a1c4e7b20026'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'cash_drawers',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('salon_id', sa.UUID(), nullable=False),
        sa.Column('opened_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('opening', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('closed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('expected', sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column('counted', sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column('reason', sa.String(length=200), nullable=False),
        sa.CheckConstraint('opening >= 0 AND counted >= 0', name='ck_cash_drawers_amounts'),
        sa.CheckConstraint(
            '(closed_at IS NULL) = (counted IS NULL) AND (closed_at IS NULL) = (expected IS NULL)', name='ck_cash_drawers_closed'
        ),
        sa.ForeignKeyConstraint(['salon_id'], ['salons.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('uq_cash_drawers_open', 'cash_drawers', ['salon_id'], unique=True, postgresql_where=sa.text('closed_at IS NULL'))
    op.create_index('ix_cash_drawers_salon_opened', 'cash_drawers', ['salon_id', 'opened_at'])
    op.create_table(
        'cash_moves',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('drawer_id', sa.UUID(), nullable=False),
        sa.Column('kind', sa.String(length=3), nullable=False),
        sa.Column('amount', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('reason', sa.String(length=200), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("amount > 0 AND kind IN ('in', 'out')", name='ck_cash_moves_amount'),
        sa.ForeignKeyConstraint(['drawer_id'], ['cash_drawers.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_cash_moves_drawer_id'), 'cash_moves', ['drawer_id'])
    op.add_column('payments', sa.Column('drawer_id', sa.UUID(), nullable=True))
    op.create_index(op.f('ix_payments_drawer_id'), 'payments', ['drawer_id'])
    op.create_foreign_key('fk_payments_drawer_id', 'payments', 'cash_drawers', ['drawer_id'], ['id'], ondelete='SET NULL')


def downgrade() -> None:
    op.drop_constraint('fk_payments_drawer_id', 'payments', type_='foreignkey')
    op.drop_index(op.f('ix_payments_drawer_id'), table_name='payments')
    op.drop_column('payments', 'drawer_id')
    op.drop_table('cash_moves')
    op.drop_table('cash_drawers')
