"""a service can have named options, each with its own price and length

Revision ID: a1c4e7b20031
Revises: a1c4e7b20030
Create Date: 2027-01-02

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c4e7b20031'
down_revision: Union[str, None] = 'a1c4e7b20030'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'service_options',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('salon_id', sa.UUID(), nullable=False),
        sa.Column('service_id', sa.UUID(), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=60), nullable=False),
        sa.Column('price', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('duration_minutes', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['salon_id'], ['salons.id']),
        sa.ForeignKeyConstraint(['service_id'], ['services.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_service_options_salon_id'), 'service_options', ['salon_id'])
    op.create_index(op.f('ix_service_options_service_id'), 'service_options', ['service_id'])
    op.add_column('booking_services', sa.Column('option_name', sa.String(length=60), nullable=True))
    # A service's name and its option together.
    op.alter_column('sale_lines', 'name', existing_type=sa.String(length=150), type_=sa.String(length=255), existing_nullable=False)


def downgrade() -> None:
    # Services keep their lowest price and shortest length. Bookings keep their price and length, not the option's name.
    op.execute("UPDATE sale_lines SET name = left(name, 150) WHERE length(name) > 150")
    op.alter_column('sale_lines', 'name', existing_type=sa.String(length=255), type_=sa.String(length=150), existing_nullable=False)
    op.drop_column('booking_services', 'option_name')
    op.drop_table('service_options')
