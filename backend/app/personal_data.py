"""Copies of what the site holds about someone, and removing it for good.

A visit and what was paid for it stay in the salon's figures, without saying whose they were.
"""

import io
import uuid
import zipfile
from datetime import datetime, timezone

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.booking_rules import lock_salon
from app.csv_file import csv_file
from app.database import Base
from app.models import (
    AuditEntry, Booking, Client, ClientPackage, ClientRecord, ClientRecordKey, Review, Sale, Salon, SalonAdmin, SalonLead, Service,
)
from app.models.booking import with_services

ERASED_NAME = "Deleted client"
PRIVATE_COLUMNS = {"password_hash", "session_version", "must_change_password", "request_id"}
NOT_IN_EXPORT = {"client_favourites", "client_record_keys"}  # other people's choices, and how records are found


class UpcomingBookings(Exception):
    """Someone still has to turn up, so nothing can be erased yet."""


def booking_details(db: Session, *conditions) -> list[dict]:
    rows = (
        db.query(Booking, Salon.name, Review).options(*with_services())
        .join(Salon, Salon.id == Booking.salon_id).outerjoin(Review, Review.booking_id == Booking.id)
        .filter(*conditions).order_by(Booking.scheduled_at)
    )
    return [
        {
            "reference": booking.reference, "salon": salon, "service": booking.service_name, "stylist": booking.staff_name,
            "services": [
                {"service": part.service_name, "stylist": part.staff_name, "time": part.starts_at.isoformat(), "price": float(part.price)}
                for part in booking.services
            ],
            "time": booking.scheduled_at.isoformat(), "price": float(booking.price), "status": booking.status,
            "name": booking.customer_name, "phone": booking.customer_phone, "email": booking.customer_email, "for": booking.gender,
            "review": {"rating": review.rating, "comment": review.comment, "shown_as": review.author} if review else None,
        }
        for booking, salon, review in rows
    ]


def package_details(db: Session, *conditions) -> list[dict]:
    rows = (
        db.query(ClientPackage, Salon.name, Service.name)
        .join(Salon, Salon.id == ClientPackage.salon_id).join(Service, Service.id == ClientPackage.service_id)
        .filter(*conditions).order_by(ClientPackage.last_day)
    )
    return [
        {"name": package.name, "salon": salon, "service": service, "visits": package.visits, "last_day": package.last_day.isoformat()}
        for package, salon, service in rows
    ]


def sale_details(db: Session, record_id: uuid.UUID) -> list[dict]:
    return [
        {
            "receipt": sale.number, "time": sale.created_at.isoformat(), "for": [item.name for item in sale.lines], "total": float(sale.total),
            "paid": float(sale.paid), "refunded": float(sale.refunded), "owed": float(sale.owed),
        }
        for sale in db.query(Sale).filter(Sale.client_record_id == record_id).order_by(Sale.created_at)
    ]


def _refuse_if_upcoming(db: Session, *conditions) -> None:
    ahead = db.query(Booking.id).filter(
        *conditions, Booking.status.in_(("pending", "confirmed")), Booking.ends_at > datetime.now(timezone.utc)
    )
    if ahead.first() is not None:
        raise UpcomingBookings


def _erase_bookings(db: Session, bookings: list[uuid.UUID]) -> None:
    db.execute(delete(Review).where(Review.booking_id.in_(bookings)))
    db.execute(update(Sale).where(Sale.booking_id.in_(bookings), Sale.customer_name != "").values(customer_name=ERASED_NAME, client_record_id=None))
    db.execute(
        update(Booking).where(Booking.id.in_(bookings))
        .values(customer_name=ERASED_NAME, customer_phone="", customer_email="", gender="other", client_record_id=None)
    )


def _erase_other_receipts(db: Session, record_id: uuid.UUID) -> None:
    """Packages and walk-ins have the client's name without having a booking."""
    bought = select(ClientPackage.id).where(ClientPackage.client_record_id == record_id)
    db.execute(update(Sale).where(Sale.sold_package_id.in_(bought) | (Sale.client_record_id == record_id)).values(customer_name=ERASED_NAME))


def erase_client_record(db: Session, record: ClientRecord) -> None:
    """Everything one salon holds about one of its clients. Call with the salon locked."""
    _refuse_if_upcoming(db, Booking.client_record_id == record.id)
    _erase_bookings(db, list(db.scalars(select(Booking.id).where(Booking.client_record_id == record.id))))
    _erase_other_receipts(db, record.id)
    db.execute(delete(ClientRecord).where(ClientRecord.id == record.id))


def erase_client(db: Session, client: Client) -> list[uuid.UUID]:
    """Everything held under a client's proven email address. Returns the salons that had some of it."""
    theirs = func.lower(Booking.customer_email) == client.email
    keys = select(ClientRecordKey.salon_id).where(ClientRecordKey.key == client.email)
    salons = sorted({*db.scalars(select(Booking.salon_id).where(theirs)), *db.scalars(keys)})
    for salon_id in salons:  # always in the same order, so two of these can't wait for each other
        lock_salon(db, salon_id)
    _refuse_if_upcoming(db, theirs)

    records = {
        *db.scalars(select(Booking.client_record_id).where(theirs, Booking.client_record_id.is_not(None))),
        *db.scalars(select(ClientRecordKey.record_id).where(ClientRecordKey.key == client.email)),
    }
    _erase_bookings(db, list(db.scalars(select(Booking.id).where(theirs))))
    db.execute(delete(ClientRecordKey).where(ClientRecordKey.key == client.email))
    for record_id in records:
        # A salon may have merged this address with another, which nobody has proven is the same person.
        left = db.query(Booking).filter(Booking.client_record_id == record_id).order_by(Booking.scheduled_at.desc()).first()
        change = (
            delete(ClientRecord) if left is None
            else update(ClientRecord).values(name=left.customer_name, phone=left.customer_phone, email=left.customer_email, notes="")
        )
        if left is None:
            _erase_other_receipts(db, record_id)
        db.execute(change.where(ClientRecord.id == record_id))
    db.execute(delete(Client).where(Client.id == client.id))
    return salons


def _salon_tables(salon_id: uuid.UUID):
    """Every table with rows of this salon, and which rows. Rows that need others come before them."""
    for table in reversed(Base.metadata.sorted_tables):
        if table.name == AuditEntry.__tablename__:
            continue
        if "salon_id" in table.c:
            yield table, table.c.salon_id == salon_id
            continue
        for key in table.foreign_keys:
            parent = key.column.table
            if "salon_id" in parent.c:
                yield table, key.parent.in_(select(parent.c.id).where(parent.c.salon_id == salon_id))
                break


def export_salon(db: Session, salon: Salon) -> bytes:
    """A zip with one spreadsheet file for each kind of record."""
    file = io.BytesIO()
    with zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED) as archive:
        tables = [(table, rows) for table, rows in _salon_tables(salon.id) if table.name not in NOT_IN_EXPORT]
        for table, rows in [(Salon.__table__, Salon.id == salon.id), *reversed(tables)]:
            columns = [column for column in table.c if column.name not in PRIVATE_COLUMNS]
            found = db.execute(select(*columns).where(rows).order_by(*table.primary_key.columns))
            archive.writestr(f"{table.name}.csv", csv_file([column.name for column in columns], found))
    return file.getvalue()


def erase_salon(db: Session, salon: Salon) -> None:
    """Removes the salon and everything in it. The log keeps what was done and when, but not by whom."""
    lock_salon(db, salon.id)
    _refuse_if_upcoming(db, Booking.salon_id == salon.id)
    sign_ins = select(func.lower(SalonAdmin.email)).where(SalonAdmin.salon_id == salon.id)
    db.execute(delete(SalonLead).where(func.lower(SalonLead.contact_email).in_(sign_ins)))
    for table, rows in _salon_tables(salon.id):
        db.execute(table.delete().where(rows))
    db.execute(
        update(AuditEntry).where(AuditEntry.salon_id == salon.id, AuditEntry.actor_role == "salon_admin")
        .values(actor_email="", target="", changes={})
    )
    db.execute(delete(Salon).where(Salon.id == salon.id))
