"""Emails about bookings.

Call these in the same transaction as the change, after a flush and before the
commit. They return whether the client gets an email.
"""

from datetime import datetime, timedelta, timezone

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.booking_link import link_for
from app.booking_rules import change_until
from app.email import site_link
from app.localtime import SALON_TZ
from app.messages import LONGEST, queue
from app.models import Booking, Sale, Salon, SalonAdmin


def _when(starts_at: datetime) -> str:
    start = starts_at.astimezone(SALON_TZ)
    return f"{start:%A} {start.day} {start:%B %Y}, {start:%H:%M} (Sri Lankan time)"


def _details(db: Session, booking: Booking, salon: Salon) -> dict[str, str]:
    details = {"Salon": salon.name, "When": _when(booking.scheduled_at)}
    if len(booking.services) == 1:
        details["Service"] = booking.service_name
        if booking.staff_name:
            details["With"] = booking.staff_name
    else:  # a row for each, with the time it starts
        for part in booking.services:
            stylist = f" with {part.staff_name}" if part.staff_name else ""
            details[f"{part.starts_at.astimezone(SALON_TZ):%H:%M}"] = part.service_name + stylist
    return {**details, "Price": f"Rs. {booking.price:,.0f}, paid at the salon", "Reference": booking.reference}


def _to_client(
    db: Session, booking: Booking, kind: str, subject: str, text: str, button: str, useful_for: timedelta = LONGEST
) -> bool:
    salon = db.get(Salon, booking.salon_id)
    details = _details(db, booking, salon)
    details["Address"] = f"{salon.address}, {salon.city}"
    return queue(
        db,
        kind,
        booking.customer_email,
        subject.format(salon=salon.name),
        [f"Hello {booking.customer_name},", text.format(salon=salon.name)],
        details,
        (button, link_for(booking.id)),
        useful_for,
    )


def _to_salon(db: Session, booking: Booking, kind: str, subject: str, text: str) -> None:
    salon = db.get(Salon, booking.salon_id)
    # Owners and managers, and the stylists it is with.
    owners = [
        email
        for (email,) in db.query(SalonAdmin.email).filter(
            SalonAdmin.salon_id == salon.id,
            or_(SalonAdmin.role != "stylist", SalonAdmin.staff_id.in_([s.staff_id for s in booking.services if s.staff_id])),
        )
    ]
    details = {"Client": booking.customer_name, "Phone": booking.customer_phone, **_details(db, booking, salon)}
    queue(db, kind, owners, subject, [text], details, ("Open your bookings", site_link("/admin/bookings")))


def booking_received(db: Session, booking: Booking) -> bool:
    """A client booked online. One email to each side, whether or not it still needs an answer."""
    if booking.status == "confirmed":
        _to_salon(
            db, booking, "booked-salon", "New booking", "You have a new booking. It was confirmed automatically, so you don't need to answer it."
        )
        return _to_client(
            db,
            booking,
            "booked-client",
            "Confirmed: your appointment at {salon}",
            "Your appointment at {salon} is confirmed.",
            "View, move or cancel",
        )
    _to_salon(
        db, booking, "requested-salon", "New booking request", "You have a new booking request. Please confirm or decline it."
    )
    return _to_client(
        db,
        booking,
        "requested-client",
        "Your booking request to {salon}",
        "We've passed your request to {salon}. It isn't confirmed yet: you'll get another email when the salon answers.",
        "View, move or cancel",
    )


def booking_confirmed(db: Session, booking: Booking) -> bool:
    return _to_client(
        db,
        booking,
        "confirmed-client",
        "Confirmed: your appointment at {salon}",
        "{salon} has confirmed your appointment.",
        "View, move or cancel",
    )


def booking_made_by_salon(db: Session, booking: Booking) -> bool:
    return _to_client(
        db,
        booking,
        "salon-booked-client",
        "Your appointment at {salon}",
        "{salon} has booked this appointment for you.",
        "View, move or cancel",
    )


def booking_changed_by_salon(db: Session, booking: Booking, previous_start: datetime, other_services: bool = False) -> bool:
    if other_services:
        text = "{salon} has changed the services of your appointment."
        if booking.scheduled_at != previous_start:
            text += " It also has a new time. It was " + _when(previous_start) + "."
    elif booking.scheduled_at == previous_start:
        text = "{salon} has changed who you will see. The time stays the same."
    else:
        text = "{salon} has moved your appointment. It was " + _when(previous_start) + ". If the new time doesn't suit you, you can move or cancel it."
    return _to_client(db, booking, "changed-client", "Changed: your appointment at {salon}", text, "View, move or cancel")


def booking_cancelled_by_salon(db: Session, booking: Booking) -> bool:
    return _to_client(
        db,
        booking,
        "cancelled-client",
        "Cancelled: your appointment at {salon}",
        "{salon} can't take this appointment, so it has been cancelled. You can book another time on the salon's page.",
        "View booking",
    )


def booking_cancelled_by_client(db: Session, booking: Booking) -> bool:
    _to_salon(
        db, booking, "client-cancelled-salon", "Booking cancelled by the client", "The client cancelled this booking. The time is free again."
    )
    return _to_client(
        db,
        booking,
        "client-cancelled-client",
        "Cancelled: your appointment at {salon}",
        "You cancelled this appointment, and we've told {salon}.",
        "View booking",
    )


def booking_moved_by_client(db: Session, booking: Booking, previous_start: datetime) -> bool:
    confirmed = booking.status == "confirmed"
    _to_salon(
        db,
        booking,
        "moved-salon",
        "Booking moved by the client",
        f"The client moved this booking from {_when(previous_start)}. "
        + ("The new time was confirmed automatically." if confirmed else "Please confirm or decline the new time."),
    )
    return _to_client(
        db,
        booking,
        "moved-client",
        "Your new time at {salon}",
        "Your new time at {salon} is confirmed."
        if confirmed
        else "We've passed your new time to {salon}. It isn't confirmed yet: you'll get another email when the salon answers.",
        "View, move or cancel",
    )


def visit_tomorrow(db: Session, booking: Booking) -> bool:
    can_change = change_until(booking, db.get(Salon, booking.salon_id)) > datetime.now(timezone.utc)
    instead = "cancel or move it" if can_change else "tell the salon"
    return _to_client(
        db,
        booking,
        "reminder-client",
        "Tomorrow: your appointment at {salon}",
        "This is a reminder of your appointment at {salon} tomorrow. If you can't come, please "
        + instead + " so someone else can have the time.",
        "View, move or cancel" if can_change else "View your booking",
        useful_for=booking.scheduled_at - datetime.now(timezone.utc),
    )


def visit_completed(db: Session, booking: Booking) -> bool:
    return _to_client(
        db,
        booking,
        "review-client",
        "How was your visit to {salon}?",
        "Thank you for visiting {salon}. A short review helps other people choose. Only your first name is shown with it.",
        "Write a review",
    )


METHOD_NAMES = {"cash": "Cash", "card": "Card", "bank_transfer": "Bank transfer", "other": "Other"}


def receipt(db: Session, booking: Booking, sale: Sale) -> bool:
    salon = db.get(Salon, sale.salon_id)
    money = lambda amount: f"Rs. {amount:,.2f}"
    details = {"Receipt": str(sale.number), "Date": _when(sale.created_at)}
    # Two lines can have the same name, so they are listed as one row.
    details["For"] = ", ".join(f"{item.name}{f' x {item.quantity}' if item.quantity > 1 else ''} {money(item.amount)}" for item in sale.lines)
    if sale.discount:
        details["Discount"] = money(sale.discount)
    details["Total"] = money(sale.total)
    if sale.tax_rate:
        details[f"Tax in the total ({sale.tax_rate.normalize():f}%)"] = money(sale.tax)
    paid = [f"{METHOD_NAMES[p.method]} {money(p.amount)}" for p in sale.payments if p.kind == "payment"]
    if paid:
        details["Paid by"] = ", ".join(paid)
    if sale.refunded:
        details["Refunded"] = money(sale.refunded)
    if sale.tax_back:
        details["Tax in the refund"] = money(sale.tax_back)
    if sale.owed:
        details["Still to pay"] = money(sale.owed)
    details["Salon"] = f"{salon.name}, {salon.address}, {salon.city}"
    if sale.tax_rate:
        details["Tax registration number"] = sale.tax_number
    return queue(
        db,
        "receipt-client",
        booking.customer_email,
        f"Your receipt from {salon.name}",
        [f"Hello {booking.customer_name},", f"Thank you for visiting {salon.name}. This is your receipt."],
        details,
    )
