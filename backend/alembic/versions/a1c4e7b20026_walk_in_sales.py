"""sell services without a booking, each with its stylist

Revision ID: a1c4e7b20026
Revises: a1c4e7b20025
Create Date: 2027-01-01

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c4e7b20026'
down_revision: Union[str, None] = 'a1c4e7b20025'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('sale_lines', sa.Column('service_id', sa.UUID(), nullable=True))
    op.create_foreign_key('fk_sale_lines_service_id', 'sale_lines', 'services', ['service_id'], ['id'], ondelete='SET NULL')
    op.create_table(
        'refund_commissions',
        sa.Column('payment_id', sa.UUID(), nullable=False),
        sa.Column('staff_id', sa.UUID(), nullable=False),
        sa.Column('amount', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.ForeignKeyConstraint(['payment_id'], ['payments.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['staff_id'], ['staff.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('payment_id', 'staff_id'),
    )
    # Until now every sale had one stylist, named by its first line.
    op.execute("""
        INSERT INTO refund_commissions (payment_id, staff_id, amount)
        SELECT p.id, l.staff_id, p.commission FROM payments p
        JOIN sale_lines l ON l.sale_id = p.sale_id AND l.position = 0
        WHERE p.kind = 'refund' AND p.commission <> 0 AND l.staff_id IS NOT NULL
    """)


def downgrade() -> None:
    op.drop_table('refund_commissions')
    op.drop_constraint('fk_sale_lines_service_id', 'sale_lines', type_='foreignkey')
    op.drop_column('sale_lines', 'service_id')
