"""owner, manager and stylist sign-ins

Revision ID: a1c4e7b20008
Revises: a1c4e7b20007
Create Date: 2026-12-29

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c4e7b20008'
down_revision: Union[str, None] = 'a1c4e7b20007'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Everyone who can sign in today is an owner.
    op.add_column('salon_admins', sa.Column('role', sa.String(length=20), nullable=False, server_default='owner'))
    op.add_column('salon_admins', sa.Column('staff_id', sa.UUID(), nullable=True))
    op.create_foreign_key('salon_admins_staff_id_fkey', 'salon_admins', 'staff', ['staff_id'], ['id'], ondelete='CASCADE')


def downgrade() -> None:
    # Older code gives every sign-in full access, so managers and stylists must not keep theirs.
    op.execute("DELETE FROM salon_admins WHERE role <> 'owner'")
    op.drop_constraint('salon_admins_staff_id_fkey', 'salon_admins', type_='foreignkey')
    op.drop_column('salon_admins', 'staff_id')
    op.drop_column('salon_admins', 'role')
