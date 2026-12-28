"""Emails about bookings.

Call these after the booking is saved. They return whether the client's email
was accepted and never raise, so a mail problem cannot undo a booking.
"""

from sqlalchemy.orm import Session

from app.email import send, site_link
from app.localtime import SALON_TZ
from app.models import Booking, Salon, SalonAdmin, Service, Staff


def _when(booking: Booking) -> str:
    start = booking.scheduled_at.astimezone(SALON_TZ)
    return f"{start:%A} {start.day} {start:%B %Y}, {start:%H:%M} (Sri Lankan time)"


def _details(db: Session, booking: Booking, salon: Salon) -> dict[str, str]:
    details = {
        "Salon": salon.name,
        "Service": db.get(Service, booking.service_id).name,
        "When": _when(booking),
        "Price": f"Rs. {booking.price:,.0f}, paid at the salon",
        "Reference": booking.reference,
    }
    if booking.staff_id is not None:
        details["With"] = db.get(Staff, booking.staff_id).name
    return details


def _to_client(db: Session, booking: Booking, kind: str, subject: str, text: str) -> bool:
    salon = db.get(Salon, booking.salon_id)
    details = _details(db, booking, salon)
    details["Address"] = f"{salon.address}, {salon.city}"
    return send(
        kind,
        booking.customer_email,
        subject.format(salon=salon.name),
        [f"Hello {booking.customer_name},", text.format(salon=salon.name)],
        details,
        ("See the salon", site_link(f"/salons/{salon.slug}")),
    )


def _to_salon(db: Session, booking: Booking, kind: str, subject: str, text: str) -> None:
    salon = db.get(Salon, booking.salon_id)
    owners = [email for (email,) in db.query(SalonAdmin.email).filter(SalonAdmin.salon_id == salon.id)]
    details = {"Client": booking.customer_name, "Phone": booking.customer_phone, **_details(db, booking, salon)}
    send(kind, owners, subject, [text], details, ("Open your bookings", site_link("/admin/bookings")))


def booking_requested(db: Session, booking: Booking) -> bool:
    _to_salon(
        db, booking, "requested-salon", "New booking request", "You have a new booking request. Please confirm or decline it."
    )
    return _to_client(
        db,
        booking,
        "requested-client",
        "Your booking request to {salon}",
        "We've passed your request to {salon}. It isn't confirmed yet: you'll get another email when the salon answers.",
    )


def booking_confirmed(db: Session, booking: Booking) -> bool:
    return _to_client(
        db, booking, "confirmed-client", "Confirmed: your appointment at {salon}", "{salon} has confirmed your appointment."
    )


def booking_cancelled_by_salon(db: Session, booking: Booking) -> bool:
    return _to_client(
        db,
        booking,
        "cancelled-client",
        "Cancelled: your appointment at {salon}",
        "{salon} can't take this appointment, so it has been cancelled. You can book another time on the salon's page.",
    )
