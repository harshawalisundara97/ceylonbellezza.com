"""products and their stock

Revision ID: a1c4e7b20012
Revises: a1c4e7b20011
Create Date: 2026-12-29

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c4e7b20012'
down_revision: Union[str, None] = 'a1c4e7b20011'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'products',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('salon_id', sa.UUID(), nullable=False),
        sa.Column('name', sa.String(length=150), nullable=False),
        sa.Column('price', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('stock', sa.Integer(), nullable=False),
        sa.Column('low_stock_at', sa.Integer(), nullable=False),
        sa.Column('archived', sa.Boolean(), nullable=False),
        sa.CheckConstraint('stock >= 0', name='ck_products_stock'),
        sa.ForeignKeyConstraint(['salon_id'], ['salons.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_products_salon_id', 'products', ['salon_id'])
    op.add_column('sale_lines', sa.Column('product_id', sa.UUID(), nullable=True))
    op.create_foreign_key('fk_sale_lines_product_id', 'sale_lines', 'products', ['product_id'], ['id'], ondelete='SET NULL')
    op.add_column('sales', sa.Column('request_id', sa.UUID(), nullable=True))
    op.create_unique_constraint('uq_sales_request', 'sales', ['salon_id', 'request_id'])


def downgrade() -> None:
    op.drop_constraint('uq_sales_request', 'sales', type_='unique')
    op.drop_column('sales', 'request_id')
    op.drop_constraint('fk_sale_lines_product_id', 'sale_lines', type_='foreignkey')
    op.drop_column('sale_lines', 'product_id')
    op.drop_table('products')
