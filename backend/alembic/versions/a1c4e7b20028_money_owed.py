"""part payment and money owed

Revision ID: a1c4e7b20028
Revises: a1c4e7b20027
Create Date: 2027-01-01

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c4e7b20028'
down_revision: Union[str, None] = 'a1c4e7b20027'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Every earlier sale was paid in full.
    op.add_column('sales', sa.Column('owed', sa.Numeric(precision=12, scale=2), server_default='0', nullable=False))
    op.add_column('sales', sa.Column('written_off', sa.Numeric(precision=12, scale=2), server_default='0', nullable=False))
    op.add_column('sales', sa.Column('client_record_id', sa.UUID(), nullable=True))
    op.create_foreign_key('fk_sales_client_record_id', 'sales', 'client_records', ['client_record_id'], ['id'], ondelete='SET NULL')
    op.create_index(op.f('ix_sales_client_record_id'), 'sales', ['client_record_id'])
    op.create_check_constraint('ck_sales_owed', 'sales', 'owed >= 0 AND written_off >= 0 AND owed + written_off <= total')
    op.create_index('ix_sales_owed', 'sales', ['salon_id', 'created_at'], postgresql_where=sa.text('owed > 0'))
    op.add_column('payments', sa.Column('request_id', sa.UUID(), nullable=True))
    op.create_unique_constraint('uq_payments_request', 'payments', ['sale_id', 'request_id'])


def downgrade() -> None:
    op.drop_constraint('uq_payments_request', 'payments', type_='unique')
    op.drop_column('payments', 'request_id')
    op.drop_index('ix_sales_owed', table_name='sales')
    op.drop_constraint('ck_sales_owed', 'sales', type_='check')
    op.drop_index(op.f('ix_sales_client_record_id'), table_name='sales')
    op.drop_constraint('fk_sales_client_record_id', 'sales', type_='foreignkey')
    op.drop_column('sales', 'client_record_id')
    op.drop_column('sales', 'written_off')
    op.drop_column('sales', 'owed')
