"""Which client a booking belongs to.

People are recognised by email address, or by phone number when they gave no email. A shared
phone alone never joins two people, since families share one: the salon can merge those itself.
"""

import re
import uuid

from sqlalchemy.orm import Session

from app.booking_rules import lock_salon
from app.models import Booking, ClientRecord, ClientRecordKey


def phone_key(phone: str) -> str:
    """077 123 4567, +94 77 123 4567 and 0094771234567 are the same number."""
    digits = re.sub(r"\D", "", phone)
    return re.sub(r"^(?:00)?94(\d{9})$", r"0\1", digits)


def booking_key(booking: Booking) -> str:
    return booking.customer_email.strip().lower() or phone_key(booking.customer_phone)


def attach(db: Session, booking: Booking) -> None:
    """Give a new booking its client. Call with the salon locked, so two bookings can't both make the record."""
    key = booking_key(booking)
    found = db.get(ClientRecordKey, (booking.salon_id, key))
    record = db.get(ClientRecord, found.record_id) if found else None
    if record is None:
        record = ClientRecord(id=uuid.uuid4(), salon_id=booking.salon_id, name="", phone="", email="")
        db.add(record)
        db.flush()
        db.add(ClientRecordKey(salon_id=booking.salon_id, key=key, record_id=record.id))
        db.flush()  # so the next booking finds it
    record.name, record.phone = booking.customer_name, booking.customer_phone
    record.email = booking.customer_email or record.email
    booking.client_record_id = record.id


def attach_missing(db: Session, salon_id: uuid.UUID) -> None:
    """Bookings from before there were records, or made by the older version during an update."""
    # Erased bookings have no phone number, and stay without a client.
    missing = db.query(Booking).filter(Booking.salon_id == salon_id, Booking.client_record_id.is_(None), Booking.customer_phone != "")
    if missing.first() is None:
        return
    lock_salon(db, salon_id)
    for booking in missing.order_by(Booking.scheduled_at).populate_existing().all():
        attach(db, booking)
    db.commit()
