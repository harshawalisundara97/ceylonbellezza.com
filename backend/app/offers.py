"""What a promotion or package takes off a booking, and when it doesn't.

The day of the visit decides, not the day it is paid. Uses are counted from the sales that are not cancelled.
A visit can have several services, so both answer with what comes off each of them, in order.
Call `promotion_discounts` and `package_discounts` with the salon locked, so the last use can't be given twice.
"""

import uuid
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from app import client_records, localtime
from app.models import Booking, ClientPackage, Package, Promotion, Sale, Service
from app.schemas.offer import (
    BookingOffers, ClientPackageRead, PackageRead, PromotionRead, PublicPackage, PublicPromotion, UsablePackage, UsablePromotion,
)

CENT = Decimal("0.01")


class NotUsable(Exception):
    """Says why, in words for the salon."""


def _uses(db: Session, column, salon_id: uuid.UUID) -> dict[uuid.UUID, int]:
    query = db.query(column, func.count()).filter(Sale.salon_id == salon_id, column.is_not(None), ~Sale.cancelled)
    return dict(query.group_by(column).all())


def _visit_day(booking: Booking):
    return booking.scheduled_at.astimezone(localtime.SALON_TZ).date()


def _client_of(db: Session, booking: Booking) -> uuid.UUID | None:
    if booking.client_record_id is None and booking.customer_phone:
        client_records.attach(db, booking)
    return booking.client_record_id


def _shared(off: Decimal, prices: list[Decimal]) -> list[Decimal]:
    """This amount over these prices, by size. Exact to the cent, and never more than a price."""
    whole, before, shares = sum(prices), Decimal(0), []
    for price in prices:
        up_to = lambda some: (off * some / whole).quantize(CENT, ROUND_HALF_UP) if whole else Decimal(0)
        shares.append(up_to(before + price) - up_to(before))
        before += price
    return shares


def promotion_discounts(db: Session, promotion: Promotion, booking: Booking) -> list[Decimal]:
    """Off every service it is for. An amount comes off once."""
    if promotion.archived:
        raise NotUsable(f"{promotion.name} has ended.")
    prices = [part.price if promotion.service_id in (None, part.service_id) else Decimal(0) for part in booking.services]
    if promotion.service_id is not None and promotion.service_id not in [part.service_id for part in booking.services]:
        raise NotUsable(f"{promotion.name} is not for this service.")
    if not promotion.first_day <= _visit_day(booking) <= promotion.last_day:
        raise NotUsable(f"{promotion.name} is not for visits on this day.")
    uses = db.query(Sale).filter(Sale.promotion_id == promotion.id, ~Sale.cancelled)
    if promotion.use_limit is not None and uses.count() >= promotion.use_limit:
        raise NotUsable(f"{promotion.name} has been used {promotion.use_limit} times, which is its limit.")
    if promotion.once_per_client:
        theirs = uses.join(Booking, Booking.id == Sale.booking_id).filter(Booking.client_record_id == _client_of(db, booking))
        if theirs.first() is not None:
            raise NotUsable(f"This client has already used {promotion.name}.")
    if promotion.amount is not None:
        return _shared(min(promotion.amount, sum(prices)), prices)
    return _shared((sum(prices) * promotion.percent / 100).quantize(CENT, ROUND_HALF_UP), prices)


def package_discounts(db: Session, package: ClientPackage, booking: Booking) -> list[Decimal]:
    """The whole price of its service, if a visit is left. One visit of a package pays for that service once."""
    if package.client_record_id != _client_of(db, booking):
        raise NotUsable("This package belongs to another client.")
    paid_for = next((n for n, part in enumerate(booking.services) if part.service_id == package.service_id), None)
    if paid_for is None:
        raise NotUsable(f"{package.name} is not for this service.")
    if _visit_day(booking) > package.last_day:
        raise NotUsable(f"{package.name} was only for visits until {package.last_day:%d %B %Y}.")
    if db.query(Sale).filter(Sale.sold_package_id == package.id, ~Sale.cancelled).first() is None:
        raise NotUsable(f"{package.name} was refunded.")
    if db.query(Sale).filter(Sale.used_package_id == package.id, ~Sale.cancelled).count() >= package.visits:
        raise NotUsable(f"All {package.visits} visits of {package.name} are used.")
    return [part.price if n == paid_for else Decimal(0) for n, part in enumerate(booking.services)]


def for_booking(db: Session, booking: Booking) -> BookingOffers:
    promotions, packages = [], {}
    for promotion in db.query(Promotion).filter(Promotion.salon_id == booking.salon_id, ~Promotion.archived).order_by(Promotion.name):
        try:
            discount = sum(promotion_discounts(db, promotion, booking))
        except NotUsable:
            continue
        promotions.append(UsablePromotion(id=promotion.id, name=promotion.name, discount=discount))
    client_id = _client_of(db, booking)
    if client_id is not None:
        for package in db.query(ClientPackage).filter(ClientPackage.client_record_id == client_id).order_by(ClientPackage.last_day):
            try:
                packages[package.id] = sum(package_discounts(db, package, booking))
            except NotUsable:
                continue
    usable = [
        UsablePackage(**package.model_dump(), discount=packages[package.id])
        for package in (of_client(db, booking.salon_id, client_id) if packages else []) if package.id in packages
    ]
    return BookingOffers(promotions=promotions, packages=usable)


def of_client(db: Session, salon_id: uuid.UUID, client_id: uuid.UUID) -> list[ClientPackageRead]:
    used, sold = _uses(db, Sale.used_package_id, salon_id), _uses(db, Sale.sold_package_id, salon_id)
    rows = (
        db.query(ClientPackage, Service.name).join(Service, Service.id == ClientPackage.service_id)
        .filter(ClientPackage.client_record_id == client_id).order_by(ClientPackage.last_day.desc(), ClientPackage.id)
    )
    found = []
    for package, service_name in rows:
        left = package.visits - used.get(package.id, 0)
        state = "refunded" if package.id not in sold else "used_up" if left <= 0 else "over" if package.last_day < localtime.today() else "active"
        found.append(ClientPackageRead(
            id=package.id, name=package.name, service_name=service_name, visits=package.visits, left=left, last_day=package.last_day, state=state,
        ))
    return found


def promotions(db: Session, salon_id: uuid.UUID) -> list[PromotionRead]:
    used, today = _uses(db, Sale.promotion_id, salon_id), localtime.today()

    def state(promotion: Promotion) -> str:
        if promotion.archived:
            return "ended"
        if promotion.last_day < today:
            return "over"
        if promotion.use_limit is not None and used.get(promotion.id, 0) >= promotion.use_limit:
            return "used_up"
        return "coming" if promotion.first_day > today else "active"

    rows = db.query(Promotion, Service.name).outerjoin(Service, Service.id == Promotion.service_id).filter(Promotion.salon_id == salon_id)
    return [
        PromotionRead(
            id=p.id, name=p.name, percent=p.percent, amount=p.amount, service_name=service_name, first_day=p.first_day, last_day=p.last_day,
            use_limit=p.use_limit, once_per_client=p.once_per_client, archived=p.archived, used=used.get(p.id, 0), state=state(p),
        )
        for p, service_name in rows.order_by(Promotion.archived, Promotion.last_day.desc(), Promotion.name)
    ]


def packages(db: Session, salon_id: uuid.UUID) -> list[PackageRead]:
    rows = db.query(Package, Service.name).join(Service, Service.id == Package.service_id).filter(Package.salon_id == salon_id)
    return [
        PackageRead(id=p.id, name=p.name, service_name=service_name, visits=p.visits, price=p.price, valid_days=p.valid_days, archived=p.archived)
        for p, service_name in rows.order_by(Package.archived, Package.name)
    ]


def public(db: Session, salon_id: uuid.UUID) -> tuple[list[PublicPromotion], list[PublicPackage]]:
    """What a visitor can have now."""
    running = [PublicPromotion(**p.model_dump()) for p in promotions(db, salon_id) if p.state == "active"]
    offered = (
        db.query(Package, Service.name).join(Service, Service.id == Package.service_id)
        .filter(Package.salon_id == salon_id, ~Package.archived, ~Service.archived).order_by(Package.name)
    )
    return running, [
        PublicPackage(name=p.name, service_name=name, visits=p.visits, price=p.price, valid_days=p.valid_days) for p, name in offered
    ]
