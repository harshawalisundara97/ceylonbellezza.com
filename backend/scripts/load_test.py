"""How quickly the API answers with many salons and bookings, on this computer.

    createdb ceylon_load
    cd backend && export ALLOW_DEMO_SEED=true DATABASE_URL=postgresql://localhost/ceylon_load
    .venv/bin/alembic upgrade head && PYTHONPATH=. .venv/bin/python scripts/load_test.py

The first run fills the database with made-up data: 300 salons and a million
bookings, one salon having 20,000 of them. It needs a database of its own with
"load" in its name, and like the demo scripts it refuses a remote one. Later
runs only measure. It fails if a page is slower than its limit.

It says how the API and its queries behave, not how fast the live site is: the
network and Neon come on top.
"""

import statistics
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import httpx
import uvicorn
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app import localtime
from app.auth.dependencies import session_token
from app.config import settings
from app.database import SessionLocal
from app.main import app
from app.models import PlatformAdmin, Salon, SalonAdmin
from scripts.demo_guard import require_demo_database

SALONS, VISITORS, PORT = 300, 5, 8099
BUSY = "load-1"
LIMIT_MS = 500  # 95 of 100 requests, with VISITORS asking at the same time
# These look through every salon and are asked for rarely: one at a time, and longer.
HEAVY, HEAVY_LIMIT_MS = {"search by day", "operator's year report"}, 1000

FILL = [
    "SELECT setseed(0.5)",
    """INSERT INTO salons (id, slug, name, category, address, city, phone, latitude, longitude, status, enabled_modules, template_settings, created_at)
       SELECT gen_random_uuid(), 'load-' || n, 'Salon ' || n, (ARRAY['mens', 'womens', 'unisex'])[1 + n % 3], '1 Main St',
              (ARRAY['Colombo', 'Kandy', 'Galle', 'Jaffna', 'Negombo'])[1 + n % 5], '', 6 + random() * 3, 80 + random(), 'active', '{}', '{}', now()
       FROM generate_series(1, :salons) n""",
    """INSERT INTO salon_hours (id, salon_id, day_of_week, start_time, end_time)
       SELECT gen_random_uuid(), id, day, '09:00', '18:00' FROM salons, generate_series(0, 6) day""",
    """INSERT INTO services (id, salon_id, name, description, category, price, duration_minutes)
       SELECT gen_random_uuid(), id, (ARRAY['Haircut', 'Colour', 'Facial', 'Manicure', 'Massage', 'Beard trim', 'Bridal', 'Threading'])[n], '', 'hair', 500 * n, 30
       FROM salons, generate_series(1, 8) n""",
    """INSERT INTO staff (id, salon_id, name, bio)
       SELECT gen_random_uuid(), id, 'Stylist ' || n, '' FROM salons, generate_series(1, 6) n WHERE n <= 3 OR slug = :busy""",
    """INSERT INTO staff_services (staff_id, service_id) SELECT staff.id, services.id FROM staff JOIN services USING (salon_id)""",
    """INSERT INTO client_records (id, salon_id, name, phone, email, notes, created_at)
       SELECT md5(id::text || n)::uuid, id, 'Client ' || n, '07' || lpad(n::text, 8, '0'), 'client' || n || '@example.com', '', now()
       FROM salons, generate_series(1, 2000) n WHERE n <= 300 OR slug = :busy""",
    """INSERT INTO client_record_keys (salon_id, key, record_id) SELECT salon_id, email, id FROM client_records""",
    # Every stylist has a visit each half hour from 09:00, on days up to two weeks from now.
    """INSERT INTO bookings (id, salon_id, service_id, staff_id, customer_name, customer_phone, customer_email, gender, scheduled_at, ends_at, price, reference, status, client_record_id)
       SELECT gen_random_uuid(), salon_id, service_id, staff_id, 'Client ' || client, '07' || lpad(client::text, 8, '0'), 'client' || client || '@example.com', 'female',
              start, start + interval '30 minutes', 1000, 'LT-' || row_number() OVER (),
              CASE WHEN start > now() THEN 'confirmed' WHEN random() < 0.1 THEN 'no_show' WHEN random() < 0.1 THEN 'cancelled' ELSE 'completed' END,
              md5(salon_id::text || client)::uuid
       FROM (
         SELECT staff.salon_id, staff.id AS staff_id, (SELECT id FROM services WHERE salon_id = staff.salon_id AND price = 500 * (1 + n % 8)) AS service_id,
                1 + (n * 7 + right(staff.name, 1)::int) % CASE WHEN slug = :busy THEN 2000 ELSE 300 END AS client,
                CAST(:last AS timestamptz) - (n / 9) * interval '1 day' + (n % 9) * interval '30 minutes' AS start
         FROM staff JOIN salons ON salons.id = staff.salon_id, generate_series(0, 3399) n WHERE n < 1100 OR slug = :busy
       ) visits""",
    """INSERT INTO booking_services (id, salon_id, booking_id, position, service_id, staff_id, starts_at, ends_at, price)
       SELECT gen_random_uuid(), salon_id, id, 0, service_id, staff_id, scheduled_at, ends_at, price FROM bookings""",
    """INSERT INTO reviews (id, booking_id, salon_id, author, rating, comment, created_at)
       SELECT gen_random_uuid(), id, salon_id, 'Client', 3 + floor(random() * 3)::int, '', scheduled_at FROM bookings WHERE status = 'completed' AND random() < 0.1""",
    "ANALYZE",
]


def fill(db) -> None:
    db.execute(text("SET LOCAL statement_timeout = 0"))  # a million rows take longer than a visitor may wait
    last = localtime.day_start(localtime.today() + timedelta(days=14)) + timedelta(hours=9)
    for statement in FILL:
        values = {"salons": SALONS, "busy": BUSY, "last": last}
        db.execute(text(statement), {name: value for name, value in values.items() if f":{name}" in statement})
    salon = db.query(Salon).filter(Salon.slug == BUSY).one()
    db.add_all([
        SalonAdmin(email="owner@example.com", password_hash="unusable", salon_id=salon.id, role="owner"),
        PlatformAdmin(email="operator@example.com", password_hash="unusable", two_step_secret="unusable"),
    ])
    db.commit()


def main() -> None:
    require_demo_database(settings.database_url)
    if "load" not in (make_url(settings.database_url).database or ""):
        sys.exit('Refused: the database needs "load" in its name. Nothing was changed.')
    with SessionLocal() as db:
        if db.query(Salon).first() is None:
            print("Filling the database, once...")
            fill(db)
        # Searching by day has a limit per visitor, and all of these come from one address.
        db.execute(text("DELETE FROM rate_limits"))
        db.commit()
        owner = session_token(db.query(SalonAdmin).filter_by(email="owner@example.com").one())
        operator = session_token(db.query(PlatformAdmin).filter_by(email="operator@example.com").one())
        service = db.execute(text("SELECT v.id FROM services v JOIN salons s ON s.id = v.salon_id WHERE slug = :busy LIMIT 1"), {"busy": BUSY}).scalar()
        print(f"{db.query(Salon).count()} salons, {db.execute(text('SELECT count(*) FROM bookings')).scalar()} bookings, {VISITORS} at a time")

    today = localtime.today()
    year = f"from_date={today - timedelta(days=364)}&to_date={today}"
    pages = {
        "salon page": (f"/salons/{BUSY}", None),
        "free times, 2 weeks": (f"/salons/{BUSY}/availability?service_id={service}", None),
        "search": ("/search?q=haircut&sort=rating", None),
        "search near me": ("/search?latitude=6.9&longitude=79.9&sort=distance", None),
        "search by day": (f"/search?free_on={today + timedelta(days=3)}", None),
        "owner's first page": ("/dashboard/overview", owner),
        "owner's day": (f"/dashboard/bookings?from_date={today}&to_date={today}", owner),
        "owner's clients": ("/dashboard/clients?q=client%2019", owner),
        "owner's year report": (f"/dashboard/reports?{year}", owner),
        "operator's year report": (f"/admin/reports?{year}", operator),
    }
    server = uvicorn.Server(uvicorn.Config(app, port=PORT, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(0.05)

    slow = []
    with httpx.Client(base_url=f"http://127.0.0.1:{PORT}", timeout=60) as client, ThreadPoolExecutor(VISITORS) as visitors:
        def ask(page: tuple[str, str | None]) -> float:
            path, token = page
            started = time.perf_counter()
            client.get(path, headers={"Authorization": f"Bearer {token}"} if token else {}).raise_for_status()
            return (time.perf_counter() - started) * 1000

        for name, page in pages.items():
            ask(page)
            heavy = name in HEAVY
            taken = sorted((map if heavy else visitors.map)(ask, [page] * 40))
            most, limit = taken[37], HEAVY_LIMIT_MS if heavy else LIMIT_MS  # 95 of 100
            print(f"{name:24} half within {statistics.median(taken):5.0f} ms, 95% within {most:5.0f} ms (limit {limit})")
            if most > limit:
                slow.append(name)
    server.should_exit = True
    if slow:
        sys.exit(f"Too slow: {', '.join(slow)}")


if __name__ == "__main__":
    main()
