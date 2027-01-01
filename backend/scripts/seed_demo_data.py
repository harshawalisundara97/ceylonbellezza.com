"""One-off script to seed demo data for local development.

Run with:
    cd backend && ALLOW_DEMO_SEED=true PYTHONPATH=. .venv/bin/python scripts/seed_demo_data.py

It refuses to run without ALLOW_DEMO_SEED=true or against a remote database.
Sign-in passwords come from DEMO_PLATFORM_ADMIN_PASSWORD and DEMO_OWNER_PASSWORD
if they are set, and the operator's authenticator key from
DEMO_PLATFORM_ADMIN_TWO_STEP_KEY. Otherwise random ones are generated and shown once.

All salons, people and contact details below are fictional demo data.
Gallery images point at the licensed stock photos bundled with the frontend
(frontend/public/images/stock, see CREDITS.md there). Staff have no photo,
so the UI shows their initials rather than a stranger's portrait.
"""

import logging

from fastapi.testclient import TestClient

from app import two_step
from app.auth.dependencies import session_token
from app.auth.security import hash_password
from app.config import settings
from app.database import SessionLocal
from app.main import app
from app.models import PlatformAdmin, SalonAdmin
from scripts.demo_guard import demo_key, demo_password, require_demo_database

PLATFORM_ADMIN_EMAIL = "admin@ceylonbellezza.com"

SALONS = [
    {
        "slug": "glamour-lk",
        "name": "Glamour Salon Colombo",
        "category": "unisex",
        "address": "123 Galle Road",
        "city": "Colombo",
        "latitude": 6.9271,
        "longitude": 79.8612,
        "admin_email": "owner@glamour.lk",
        "services": [
            {
                "name": "Women's Haircut",
                "category": "hair",
                "price": 2500.0,
                "duration_minutes": 45,
                "description": "Wash, cut, and style.",
            },
            {
                "name": "Hair Coloring",
                "category": "hair",
                "price": 6500.0,
                "duration_minutes": 120,
                "description": "Full color with premium products.",
            },
            {
                "name": "Bridal Makeup",
                "category": "bridal",
                "price": 15000.0,
                "duration_minutes": 180,
                "description": "Full bridal makeup and hair styling.",
            },
        ],
        "staff": [
            {
                "name": "Nadeesha Perera",
                "bio": "Senior stylist, 10+ years experience.",
                "photo_url": None,
            },
            {
                "name": "Kavindi Silva",
                "bio": "Color specialist.",
                "photo_url": None,
            },
        ],
        "gallery": [
            {
                "image_url": "/images/stock/salon-interior.jpg",
                "caption": "Salon interior",
            },
            {
                "image_url": "/images/stock/makeup.jpg",
                "caption": "Bridal look",
            },
        ],
        "content": {
            "about_us": "Glamour Salon Colombo has been Colombo's go-to destination for hair and bridal beauty since 2015.",
            "contact_info": "Open Tue-Sun, 9am-7pm. Call 011-234-5678 to book.",
        },
    },
    {
        "slug": "the-gents-room",
        "name": "The Gents Room",
        "category": "mens",
        "address": "45 Marine Drive",
        "city": "Colombo",
        "latitude": 6.9147,
        "longitude": 79.8489,
        "admin_email": "owner@gentsroom.lk",
        "services": [
            {
                "name": "Classic Haircut",
                "category": "hair",
                "price": 1200.0,
                "duration_minutes": 30,
                "description": "Precision cut and style.",
            },
            {
                "name": "Beard Trim & Shape",
                "category": "grooming",
                "price": 800.0,
                "duration_minutes": 20,
                "description": "Trim, shape, and hot towel finish.",
            },
            {
                "name": "Hot Towel Shave",
                "category": "grooming",
                "price": 1500.0,
                "duration_minutes": 40,
                "description": "Traditional straight-razor shave.",
            },
        ],
        "staff": [
            {
                "name": "Kasun Fernando",
                "bio": "Master barber.",
                "photo_url": None,
            },
        ],
        "gallery": [
            {
                "image_url": "/images/stock/barber-cut.jpg",
                "caption": "Barber chairs",
            },
        ],
        "content": {
            "about_us": "The Gents Room is a classic barbershop bringing old-school grooming to modern Colombo.",
            "contact_info": "Open daily, 10am-8pm. Walk-ins welcome.",
        },
    },
    {
        "slug": "serendib-beauty-kandy",
        "name": "Serendib Beauty Lounge",
        "category": "womens",
        "address": "88 Peradeniya Road",
        "city": "Kandy",
        "latitude": 7.2906,
        "longitude": 80.6337,
        "admin_email": "owner@serendibbeauty.lk",
        "services": [
            {
                "name": "Signature Blowout",
                "category": "hair",
                "price": 3000.0,
                "duration_minutes": 50,
                "description": "Wash, blow-dry, and finish for a salon-fresh look.",
            },
            {
                "name": "Keratin Treatment",
                "category": "hair",
                "price": 12000.0,
                "duration_minutes": 150,
                "description": "Smoothing treatment for frizz-free, glossy hair.",
            },
            {
                "name": "Party Makeup",
                "category": "makeup",
                "price": 5500.0,
                "duration_minutes": 60,
                "description": "Full face makeup for events and special occasions.",
            },
        ],
        "staff": [
            {
                "name": "Dilani Wickramasinghe",
                "bio": "Creative director, trained in London.",
                "photo_url": None,
            },
            {
                "name": "Ruwangi Jayasuriya",
                "bio": "Makeup artist specializing in bridal and editorial looks.",
                "photo_url": None,
            },
        ],
        "gallery": [
            {
                "image_url": "/images/stock/salon-interior.jpg",
                "caption": "Styling stations",
            },
            {
                "image_url": "/images/stock/makeup.jpg",
                "caption": "Event-ready makeup",
            },
        ],
        "content": {
            "about_us": "Serendib Beauty Lounge brings Kandy a boutique salon experience, blending international techniques with warm Sri Lankan hospitality.",
            "contact_info": "Open Mon-Sat, 9am-6.30pm. Call 081-222-3344 to book.",
        },
    },
    {
        "slug": "royal-barber-galle",
        "name": "Royal Barber Co.",
        "category": "mens",
        "address": "12 Lighthouse Street, Galle Fort",
        "city": "Galle",
        "latitude": 6.0329,
        "longitude": 80.2168,
        "admin_email": "owner@royalbarber.lk",
        "services": [
            {
                "name": "Fort Signature Cut",
                "category": "hair",
                "price": 1800.0,
                "duration_minutes": 35,
                "description": "Modern cut with a wash and style finish.",
            },
            {
                "name": "Beard Sculpting",
                "category": "grooming",
                "price": 1000.0,
                "duration_minutes": 25,
                "description": "Precision beard shaping with hot towel finish.",
            },
            {
                "name": "Head & Shoulder Massage",
                "category": "grooming",
                "price": 1500.0,
                "duration_minutes": 30,
                "description": "Relaxing massage to relieve tension.",
            },
        ],
        "staff": [
            {
                "name": "Chamara Rathnayake",
                "bio": "Owner-barber, 15+ years in the trade.",
                "photo_url": None,
            },
        ],
        "gallery": [
            {
                "image_url": "/images/stock/barber-cut.jpg",
                "caption": "Barber station",
            },
        ],
        "content": {
            "about_us": "Royal Barber Co. sits inside historic Galle Fort, offering classic grooming with sea-breeze charm.",
            "contact_info": "Open daily, 9am-7pm. Walk-ins welcome, call 091-222-5566 to reserve.",
        },
    },
    {
        "slug": "negombo-hair-studio",
        "name": "Negombo Hair & Beauty Studio",
        "category": "unisex",
        "address": "210 Lewis Place",
        "city": "Negombo",
        "latitude": 7.2083,
        "longitude": 79.8358,
        "admin_email": "owner@negombohair.lk",
        "services": [
            {
                "name": "Unisex Haircut",
                "category": "hair",
                "price": 1500.0,
                "duration_minutes": 30,
                "description": "Cut and style for any hair type.",
            },
            {
                "name": "Hair Spa Treatment",
                "category": "hair",
                "price": 4000.0,
                "duration_minutes": 60,
                "description": "Deep conditioning treatment for damaged or dry hair.",
            },
        ],
        "staff": [
            {
                "name": "Sanduni Gunawardena",
                "bio": "Stylist and colorist.",
                "photo_url": None,
            },
            {
                "name": "Ashan Peiris",
                "bio": "Barber and grooming specialist.",
                "photo_url": None,
            },
        ],
        "gallery": [
            {
                "image_url": "/images/stock/salon-interior.jpg",
                "caption": "Salon floor",
            },
        ],
        "content": {
            "about_us": "A family-friendly salon near Negombo beach, serving the whole community since 2018.",
            "contact_info": "Open Tue-Sun, 9am-7pm. Call 031-222-7788 to book.",
        },
    },
    {
        "slug": "jaffna-glow-salon",
        "name": "Jaffna Glow Beauty Salon",
        "category": "womens",
        "address": "56 Hospital Road",
        "city": "Jaffna",
        "latitude": 9.6615,
        "longitude": 80.0255,
        "admin_email": "owner@jaffnaglow.lk",
        "services": [
            {
                "name": "Classic Haircut & Style",
                "category": "hair",
                "price": 1800.0,
                "duration_minutes": 40,
                "description": "Cut and style tailored to face shape.",
            },
            {
                "name": "Bridal Package",
                "category": "bridal",
                "price": 18000.0,
                "duration_minutes": 210,
                "description": "Complete bridal hair and makeup package.",
            },
        ],
        "staff": [
            {
                "name": "Kavya Thevarajah",
                "bio": "Bridal specialist with 8 years of experience.",
                "photo_url": None,
            },
        ],
        "gallery": [
            {
                "image_url": "/images/stock/makeup.jpg",
                "caption": "Bridal styling",
            },
        ],
        "content": {
            "about_us": "Jaffna Glow Beauty Salon is the north's trusted name for bridal beauty and everyday styling.",
            "contact_info": "Open Mon-Sat, 9.30am-6pm. Call 021-222-9900 to book.",
        },
    },
    {
        "slug": "kurunegala-gentlemens-grooming",
        "name": "Kurunegala Gentlemen's Grooming",
        "category": "mens",
        "address": "34 Kandy Road",
        "city": "Kurunegala",
        "latitude": 7.4863,
        "longitude": 80.3623,
        "admin_email": "owner@kurunegalagrooming.lk",
        "services": [
            {
                "name": "Executive Haircut",
                "category": "hair",
                "price": 1300.0,
                "duration_minutes": 30,
                "description": "Sharp, professional cut and style.",
            },
            {
                "name": "Traditional Shave",
                "category": "grooming",
                "price": 900.0,
                "duration_minutes": 25,
                "description": "Classic straight-razor shave with hot towel.",
            },
        ],
        "staff": [
            {
                "name": "Nuwan Bandara",
                "bio": "Barber, trained in classic and modern techniques.",
                "photo_url": None,
            },
        ],
        "gallery": [
            {
                "image_url": "/images/stock/barber-cut.jpg",
                "caption": "Grooming chairs",
            },
        ],
        "content": {
            "about_us": "Kurunegala Gentlemen's Grooming offers classic barbering with modern comfort in the heart of town.",
            "contact_info": "Open daily, 8.30am-8pm. Walk-ins welcome.",
        },
    },
    {
        "slug": "tea-hills-spa-nuwara-eliya",
        "name": "Tea Hills Spa & Salon",
        "category": "unisex",
        "address": "5 Grand Hotel Road",
        "city": "Nuwara Eliya",
        "latitude": 6.9497,
        "longitude": 80.7891,
        "admin_email": "owner@teahillsspa.lk",
        "services": [
            {
                "name": "Mountain Fresh Haircut",
                "category": "hair",
                "price": 1700.0,
                "duration_minutes": 35,
                "description": "Cut and style for any hair type.",
            },
            {
                "name": "Aromatherapy Facial",
                "category": "skincare",
                "price": 4500.0,
                "duration_minutes": 50,
                "description": "Relaxing facial using locally sourced tea and herbal extracts.",
            },
        ],
        "staff": [
            {
                "name": "Ishara Fernando",
                "bio": "Spa therapist and hairstylist.",
                "photo_url": None,
            },
        ],
        "gallery": [
            {
                "image_url": "/images/stock/salon-interior.jpg",
                "caption": "Spa and salon interior",
            },
        ],
        "content": {
            "about_us": "Tea Hills Spa & Salon offers a relaxing retreat in the cool climate of Nuwara Eliya, blending hair care with spa treatments.",
            "contact_info": "Open daily, 9am-6pm. Call 052-222-3311 to book.",
        },
    },
]


def ensure_platform_admin(password: str, key: str, key_generated: bool) -> tuple[str, bool]:
    """Return a session token for the platform admin and whether the account was created now."""
    db = SessionLocal()
    try:
        admin = db.query(PlatformAdmin).filter(PlatformAdmin.email == PLATFORM_ADMIN_EMAIL).first()
        created = admin is None
        if created:
            admin = PlatformAdmin(email=PLATFORM_ADMIN_EMAIL, password_hash=hash_password(password))
            db.add(admin)
            db.commit()
            print(f"Created platform admin: {PLATFORM_ADMIN_EMAIL}")
        else:
            print(f"Platform admin already exists, password unchanged: {PLATFORM_ADMIN_EMAIL}")
        if admin.two_step_secret is None:
            two_step.turn_on(admin, key, step=0)
            db.commit()
            if key_generated:
                print(f"  Generated key for an authenticator app, shown once: {key}")
        return session_token(admin), created
    finally:
        db.close()


def set_owner_password(owner_email: str, password: str) -> None:
    """Demo owners get the demo password instead of an invitation."""
    db = SessionLocal()
    try:
        db.query(SalonAdmin).filter(SalonAdmin.email == owner_email).one().set_password(password)
        db.commit()
    finally:
        db.close()


def main() -> None:
    require_demo_database(settings.database_url)
    platform_password, platform_generated = demo_password("DEMO_PLATFORM_ADMIN_PASSWORD")
    owner_password, owner_generated = demo_password("DEMO_OWNER_PASSWORD")

    key, key_generated = demo_key("DEMO_PLATFORM_ADMIN_TWO_STEP_KEY")

    token, platform_created = ensure_platform_admin(platform_password, key, key_generated)
    if platform_created and platform_generated:
        print(f"  Generated password, shown once: {platform_password}")
    logging.getLogger("app").setLevel(logging.WARNING)  # request logs would hide the passwords shown here
    settings.resend_api_key = ""  # the owners are fictional: never email their invitations
    client = TestClient(app)

    # Signed directly instead of signing in, so a second run works even though
    # the password of an existing account is not known here.
    platform_headers = {"Authorization": f"Bearer {token}"}
    owner_password_shown = False

    for salon_data in SALONS:
        salon_data = {**salon_data}
        services = salon_data.pop("services")
        staff = salon_data.pop("staff")
        gallery = salon_data.pop("gallery")
        content = salon_data.pop("content")

        create_response = client.post("/admin/salons", json=salon_data, headers=platform_headers)
        if create_response.status_code == 409:
            print(f"Salon already exists, skipping: {salon_data['slug']}")
            continue
        create_response.raise_for_status()
        print(f"Created salon: {salon_data['slug']} (owner: {salon_data['admin_email']})")
        if owner_generated and not owner_password_shown:
            print(f"  Generated password for all new demo owners, shown once: {owner_password}")
            owner_password_shown = True

        set_owner_password(salon_data["admin_email"], owner_password)
        salon_login = client.post(
            "/auth/salon-admin/login",
            json={"email": salon_data["admin_email"], "password": owner_password},
        )
        salon_login.raise_for_status()
        salon_headers = {"Authorization": f"Bearer {salon_login.json()['access_token']}"}

        for service in services:
            client.post("/dashboard/services", json=service, headers=salon_headers).raise_for_status()
        for staff_member in staff:
            client.post("/dashboard/staff", json=staff_member, headers=salon_headers).raise_for_status()
        for item in gallery:
            client.post("/dashboard/gallery", json=item, headers=salon_headers).raise_for_status()
        for key, value in content.items():
            client.put(f"/dashboard/content/{key}", json={"value": value}, headers=salon_headers).raise_for_status()

        print(f"Populated services/staff/gallery/content for: {salon_data['slug']}")


if __name__ == "__main__":
    main()
