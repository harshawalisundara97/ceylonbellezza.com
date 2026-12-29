"""client accounts and favourite salons

Revision ID: a1c4e7b20010
Revises: a1c4e7b20009
Create Date: 2026-12-29

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c4e7b20010'
down_revision: Union[str, None] = 'a1c4e7b20009'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'clients',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('sign_ins', sa.Integer(), server_default='0', nullable=False),
        sa.Column('session_version', sa.Integer(), server_default='0', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email', name='uq_clients_email'),
    )
    op.create_table(
        'client_favourites',
        sa.Column('client_id', sa.UUID(), nullable=False),
        sa.Column('salon_id', sa.UUID(), nullable=False),
        sa.ForeignKeyConstraint(['client_id'], ['clients.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['salon_id'], ['salons.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('client_id', 'salon_id'),
    )
    op.create_index('ix_bookings_client_email', 'bookings', [sa.text('lower(customer_email)')])


def downgrade() -> None:
    op.drop_index('ix_bookings_client_email', table_name='bookings')
    op.drop_table('client_favourites')
    op.drop_table('clients')
