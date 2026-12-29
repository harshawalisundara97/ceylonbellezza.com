"""promotions and packages

Revision ID: a1c4e7b20016
Revises: a1c4e7b20015
Create Date: 2026-12-29

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c4e7b20016'
down_revision: Union[str, None] = 'a1c4e7b20015'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

LINKS = (('promotion_id', 'promotions'), ('used_package_id', 'client_packages'), ('sold_package_id', 'client_packages'))


def upgrade() -> None:
    money = sa.Numeric(precision=10, scale=2)
    op.create_table(
        'promotions',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('salon_id', sa.UUID(), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('percent', sa.Integer(), nullable=True),
        sa.Column('amount', money, nullable=True),
        sa.Column('service_id', sa.UUID(), nullable=True),
        sa.Column('first_day', sa.Date(), nullable=False),
        sa.Column('last_day', sa.Date(), nullable=False),
        sa.Column('use_limit', sa.Integer(), nullable=True),
        sa.Column('once_per_client', sa.Boolean(), nullable=False),
        sa.Column('archived', sa.Boolean(), nullable=False),
        sa.CheckConstraint('(percent IS NULL) <> (amount IS NULL)', name='ck_promotions_kind'),
        sa.CheckConstraint('first_day <= last_day', name='ck_promotions_days'),
        sa.ForeignKeyConstraint(['salon_id'], ['salons.id']),
        sa.ForeignKeyConstraint(['service_id'], ['services.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_promotions_salon_id', 'promotions', ['salon_id'])
    op.create_table(
        'packages',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('salon_id', sa.UUID(), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('service_id', sa.UUID(), nullable=False),
        sa.Column('visits', sa.Integer(), nullable=False),
        sa.Column('price', money, nullable=False),
        sa.Column('valid_days', sa.Integer(), nullable=False),
        sa.Column('archived', sa.Boolean(), nullable=False),
        sa.CheckConstraint('visits > 0 AND price > 0 AND valid_days > 0', name='ck_packages_terms'),
        sa.ForeignKeyConstraint(['salon_id'], ['salons.id']),
        sa.ForeignKeyConstraint(['service_id'], ['services.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_packages_salon_id', 'packages', ['salon_id'])
    op.create_table(
        'client_packages',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('salon_id', sa.UUID(), nullable=False),
        sa.Column('client_record_id', sa.UUID(), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('service_id', sa.UUID(), nullable=False),
        sa.Column('visits', sa.Integer(), nullable=False),
        sa.Column('last_day', sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(['salon_id'], ['salons.id']),
        sa.ForeignKeyConstraint(['client_record_id'], ['client_records.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['service_id'], ['services.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_client_packages_salon_id', 'client_packages', ['salon_id'])
    op.create_index('ix_client_packages_client_record_id', 'client_packages', ['client_record_id'])
    op.add_column('sales', sa.Column('cancelled', sa.Boolean(), server_default=sa.false(), nullable=False))
    for column, table in LINKS:
        op.add_column('sales', sa.Column(column, sa.UUID(), nullable=True))
        op.create_foreign_key(f'fk_sales_{column}', 'sales', table, [column], ['id'], ondelete='SET NULL')
        op.create_index(f'ix_sales_{column}', 'sales', [column])
    op.execute("""
        UPDATE sales SET cancelled = true
        WHERE total > 0 AND total <= (SELECT sum(amount) FROM payments WHERE sale_id = sales.id AND kind = 'refund')
    """)


def downgrade() -> None:
    for column, _ in LINKS:
        op.drop_column('sales', column)
    op.drop_column('sales', 'cancelled')
    op.drop_table('client_packages')
    op.drop_table('packages')
    op.drop_table('promotions')
