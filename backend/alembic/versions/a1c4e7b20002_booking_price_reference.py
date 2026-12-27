"""store the price and a readable reference on each booking

Revision ID: a1c4e7b20002
Revises: a1c4e7b20001
Create Date: 2026-12-27

"""
import secrets
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1c4e7b20002'
down_revision: Union[str, None] = 'a1c4e7b20001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ALPHABET = "23456789ABCDEFGHJKMNPQRSTVWXYZ"


def upgrade() -> None:
    op.add_column('bookings', sa.Column('price', sa.Numeric(10, 2), nullable=True))
    op.add_column('bookings', sa.Column('reference', sa.String(20), nullable=True))
    # The price at booking time was never stored, so today's price is the best available.
    op.execute("UPDATE bookings SET price = services.price FROM services WHERE services.id = bookings.service_id")

    connection = op.get_bind()
    ids = [row[0] for row in connection.execute(sa.text("SELECT id FROM bookings"))]
    references: set[str] = set()
    while len(references) < len(ids):
        references.add("CB-" + "".join(secrets.choice(ALPHABET) for _ in range(8)))
    if ids:
        connection.execute(
            sa.text("UPDATE bookings SET reference = :reference WHERE id = :id"),
            [{"id": booking_id, "reference": reference} for booking_id, reference in zip(ids, references)],
        )

    op.alter_column('bookings', 'price', nullable=False)
    op.alter_column('bookings', 'reference', nullable=False)
    op.create_index('ix_bookings_reference', 'bookings', ['reference'], unique=True)


def downgrade() -> None:
    op.drop_index('ix_bookings_reference', table_name='bookings')
    op.drop_column('bookings', 'reference')
    op.drop_column('bookings', 'price')
