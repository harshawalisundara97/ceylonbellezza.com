"""let the server end sessions, and mark temporary passwords

Revision ID: a1c4e7b20005
Revises: a1c4e7b20004
Create Date: 2026-12-28

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c4e7b20005'
down_revision: Union[str, None] = 'a1c4e7b20004'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    for table in ('platform_admins', 'salon_admins'):
        op.add_column(table, sa.Column('session_version', sa.Integer(), server_default='1', nullable=False))
        op.add_column(table, sa.Column('must_change_password', sa.Boolean(), server_default='false', nullable=False))


def downgrade() -> None:
    for table in ('platform_admins', 'salon_admins'):
        op.drop_column(table, 'must_change_password')
        op.drop_column(table, 'session_version')
