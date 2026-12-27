"""Add demo activity on top of seed_demo_data.py, for local development and screenshots.

Run after seed_demo_data.py:
    cd backend && ALLOW_DEMO_SEED=true PYTHONPATH=. .venv/bin/python scripts/seed_demo_activity.py

Like seed_demo_data.py, it refuses to run (also with --remove) without
ALLOW_DEMO_SEED=true or against a remote database.

What it does (all of it fictional demo data):
- gives every salon a cover photo from the bundled stock images
  (template_settings["hero_image"]), chosen by salon category;
- moves gallery items that still point at external image hosts onto the
  bundled stock images, and clears external staff photo URLs;
- gives every staff member working hours (Mon-Sat 09:00-18:00) if they have none;
- creates bookings from 60 days ago to 14 days ahead. Every demo client uses an
  @example.com address, so demo bookings are easy to tell apart and remove
  (pass --remove to delete them).

Running it twice does not duplicate bookings: salons that already have
@example.com bookings are skipped.
"""

import random
import sys
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select

from app.config import settings
from app.database import SessionLocal
from app.models import Booking, GalleryItem, Salon, Service, Staff
from app.models.staff import StaffAvailability
from scripts.demo_guard import require_demo_database

DEMO_DOMAIN = "@example.com"
LOCAL_TZ = ZoneInfo("Asia/Colombo")

COVERS = {
    "womens": "/images/stock/hair-styling.jpg",
    "mens": "/images/stock/barber-cut.jpg",
    "unisex": "/images/stock/salon-interior.jpg",
}
GALLERY_BY_CATEGORY = {
    "womens": ["/images/stock/hair-styling.jpg", "/images/stock/makeup.jpg", "/images/stock/spa.jpg"],
    "mens": ["/images/stock/barber-cut.jpg", "/images/stock/barber-tools.jpg"],
    "unisex": ["/images/stock/salon-interior.jpg", "/images/stock/spa.jpg", "/images/stock/makeup.jpg"],
}

FIRST_NAMES = [
    "Amaya", "Tharushi", "Dilini", "Sachini", "Nethmi", "Ishara", "Minoli", "Hiruni",
    "Kasun", "Nuwan", "Chamath", "Ravindu", "Supun", "Dinesh", "Lahiru", "Pasindu",
]
LAST_NAMES = ["Fernando", "Perera", "Jayasinghe", "Wickramasinghe", "Bandara", "Rajapaksha", "Gunasekara", "Dias"]


def demo_clients(rng: random.Random, count: int) -> list[dict]:
    clients = []
    used = set()
    while len(clients) < count:
        first, last = rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)
        if (first, last) in used:
            continue
        used.add((first, last))
        clients.append(
            {
                "name": f"{first} {last}",
                "email": f"{first.lower()}.{last[0].lower()}{DEMO_DOMAIN}",
                # 070 is not an allocated Sri Lankan mobile prefix: clearly fake.
                "phone": f"+94 70 {rng.randint(100, 999)} {rng.randint(1000, 9999)}",
                "gender": "male" if first in FIRST_NAMES[8:] else "female",
            }
        )
    return clients


def is_external(url: str | None) -> bool:
    return bool(url) and url.startswith("http")


def fix_images(db, salon: Salon) -> None:
    settings = dict(salon.template_settings or {})
    if not settings.get("hero_image"):
        settings["hero_image"] = COVERS.get(salon.category, COVERS["unisex"])
        salon.template_settings = settings

    pool = GALLERY_BY_CATEGORY.get(salon.category, GALLERY_BY_CATEGORY["unisex"])
    items = db.scalars(select(GalleryItem).where(GalleryItem.salon_id == salon.id)).all()
    for index, item in enumerate(items):
        if is_external(item.image_url):
            item.image_url = pool[index % len(pool)]

    for member in db.scalars(select(Staff).where(Staff.salon_id == salon.id)).all():
        if is_external(member.photo_url):
            member.photo_url = None


def ensure_hours(db, salon: Salon) -> list[Staff]:
    staff = db.scalars(select(Staff).where(Staff.salon_id == salon.id)).all()
    for member in staff:
        has_hours = db.scalar(select(StaffAvailability.id).where(StaffAvailability.staff_id == member.id).limit(1))
        if not has_hours:
            for day in range(6):  # Monday..Saturday
                db.add(StaffAvailability(staff_id=member.id, day_of_week=day, start_time="09:00", end_time="18:00"))
    return staff


def add_bookings(db, salon: Salon, staff: list[Staff], rng: random.Random) -> int:
    already = db.scalar(
        select(Booking.id).where(Booking.salon_id == salon.id, Booking.customer_email.like(f"%{DEMO_DOMAIN}")).limit(1)
    )
    if already:
        return 0
    services = db.scalars(select(Service).where(Service.salon_id == salon.id)).all()
    if not services:
        return 0

    clients = demo_clients(rng, 14)
    regulars = clients[:5]
    today = datetime.now(LOCAL_TZ).date()
    now = datetime.now(timezone.utc)
    taken: list[tuple] = [
        (b.staff_id, b.scheduled_at, b.ends_at)
        for b in db.scalars(select(Booking).where(Booking.salon_id == salon.id)).all()
    ]
    created = 0

    for offset in range(-60, 15):
        day = today + timedelta(days=offset)
        if day.weekday() == 6:  # closed Sundays
            continue
        per_day = rng.choice([0, 1, 1, 2, 2, 3]) if offset < 0 else rng.choice([0, 1, 2, 2, 3])
        for _ in range(per_day):
            member = rng.choice(staff) if staff and rng.random() > 0.15 else None
            local_start = datetime.combine(day, time(rng.randint(9, 16), rng.choice([0, 30])), LOCAL_TZ)
            scheduled = local_start.astimezone(timezone.utc)
            service = rng.choice(services)
            ends_at = scheduled + timedelta(minutes=service.duration_minutes)
            member_id = member.id if member else None
            if any(who == member_id and start < ends_at and end > scheduled for who, start, end in taken):
                continue
            taken.append((member_id, scheduled, ends_at))

            if scheduled < now:
                status = rng.choices(["completed", "cancelled"], weights=[88, 12])[0]
            elif offset <= 2:
                status = rng.choices(["confirmed", "pending"], weights=[60, 40])[0]
            else:
                status = rng.choices(["pending", "confirmed"], weights=[55, 45])[0]

            client = rng.choice(regulars) if rng.random() < 0.45 else rng.choice(clients)
            db.add(
                Booking(
                    salon_id=salon.id,
                    service_id=service.id,
                    staff_id=member.id if member else None,
                    customer_name=client["name"],
                    customer_phone=client["phone"],
                    customer_email=client["email"],
                    gender=client["gender"],
                    scheduled_at=scheduled,
                    ends_at=ends_at,
                    price=service.price,
                    status=status,
                )
            )
            created += 1
    return created


def remove_demo_bookings() -> None:
    db = SessionLocal()
    try:
        result = db.execute(delete(Booking).where(Booking.customer_email.like(f"%{DEMO_DOMAIN}")))
        db.commit()
        print(f"Removed {result.rowcount} demo bookings")
    finally:
        db.close()


def main() -> None:
    require_demo_database(settings.database_url)
    if "--remove" in sys.argv:
        remove_demo_bookings()
        return
    db = SessionLocal()
    try:
        for salon in db.scalars(select(Salon).order_by(Salon.slug)).all():
            rng = random.Random(salon.slug)  # stable per salon
            fix_images(db, salon)
            staff = ensure_hours(db, salon)
            db.flush()
            created = add_bookings(db, salon, staff, rng)
            print(f"{salon.slug}: {created} demo bookings added")
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    main()
