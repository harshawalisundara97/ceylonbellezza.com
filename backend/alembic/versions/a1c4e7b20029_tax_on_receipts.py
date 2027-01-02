"""tax on receipts

Revision ID: a1c4e7b20029
Revises: a1c4e7b20028
Create Date: 2027-01-01

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c4e7b20029'
down_revision: Union[str, None] = 'a1c4e7b20028'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'tax_settings',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('salon_id', sa.UUID(), nullable=False),
        sa.Column('starts_on', sa.Date(), nullable=False),
        sa.Column('rate', sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column('registration_number', sa.String(length=30), nullable=False),
        sa.CheckConstraint("rate >= 0 AND rate <= 100 AND (rate = 0 OR registration_number <> '')", name='ck_tax_settings_rate'),
        sa.ForeignKeyConstraint(['salon_id'], ['salons.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('salon_id', 'starts_on', name='uq_tax_settings_day'),
    )
    # No earlier receipt had tax on it.
    op.add_column('sales', sa.Column('tax_rate', sa.Numeric(precision=5, scale=2), server_default='0', nullable=False))
    op.add_column('sales', sa.Column('tax_number', sa.String(length=30), server_default='', nullable=False))
    op.add_column('sales', sa.Column('tax', sa.Numeric(precision=12, scale=2), server_default='0', nullable=False))
    op.add_column('sales', sa.Column('undone_at', sa.DateTime(timezone=True), nullable=True))
    op.create_check_constraint('ck_sales_tax', 'sales', 'tax_rate >= 0 AND tax >= 0 AND tax <= total')
    op.add_column('payments', sa.Column('tax', sa.Numeric(precision=12, scale=2), server_default='0', nullable=False))


def downgrade() -> None:
    op.drop_column('payments', 'tax')
    op.drop_constraint('ck_sales_tax', 'sales', type_='check')
    op.drop_column('sales', 'undone_at')
    op.drop_column('sales', 'tax')
    op.drop_column('sales', 'tax_number')
    op.drop_column('sales', 'tax_rate')
    op.drop_table('tax_settings')
