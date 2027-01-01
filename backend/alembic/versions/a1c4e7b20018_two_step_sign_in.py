"""two-step sign-in for operators

Revision ID: a1c4e7b20018
Revises: a1c4e7b20017
Create Date: 2027-01-01

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c4e7b20018'
down_revision: Union[str, None] = 'a1c4e7b20017'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('platform_admins', sa.Column('two_step_secret', sa.String(length=255), nullable=True))
    op.add_column('platform_admins', sa.Column('two_step_used', sa.BigInteger(), server_default='0', nullable=False))
    op.add_column('platform_admins', sa.Column('recovery_codes', sa.JSON(), server_default='[]', nullable=False))


def downgrade() -> None:
    op.drop_column('platform_admins', 'recovery_codes')
    op.drop_column('platform_admins', 'two_step_used')
    op.drop_column('platform_admins', 'two_step_secret')
