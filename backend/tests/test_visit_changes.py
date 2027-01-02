"""CBZ-090: the salon books, changes and charges for several services in one visit."""

import csv
import io
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app import localtime
from app.booking_link import token_for
from app.booking_rules import Part, place
from app.models import AuditEntry, Booking, ClientRecord, Salon, Service, Staff
from tests.conftest import member_token, owner_token
from tests.test_schedule import DAY, at
from tests.test_visits import Visits

CLIENT = {"customer_name": "Jane Perera", "customer_phone": "0771234567", "customer_email": "jane@example.com", "gender": "female"}
AN_HOUR_AGO = datetime.now(timezone.utc).replace(second=0, microsecond=0) - timedelta(minutes=70)


class Console(Visits):
    def call(self, method, path, body=None, **more):
        return self.owner(method, f"/dashboard{path}", json=body, **more)

    def change(self, booking, *services, start=None):
        """Each is a part of the visit to keep, or a (service, stylist) to add."""
        chosen = [
            {"service_id": str(s[0].id), "staff_id": str(s[1].id) if s[1] else None} if isinstance(s, tuple)
            else {"id": str(s.id), "service_id": str(s.service_id), "staff_id": str(s.staff_id) if s.staff_id else None}
            for s in services
        ]
        body = {"scheduled_at": (start or booking.scheduled_at).isoformat(), "services": chosen}
        answer = self.call("POST", f"/bookings/{booking.id}/move", body)
        self.db.expire_all()
        return answer

    def started(self, *chosen, status="confirmed", start=AN_HOUR_AGO):
        booking = Booking(salon_id=self.salon.id, status=status, **CLIENT)
        place(booking, start, [Part.of(service, member and member.id) for service, member in chosen])
        self.db.add(booking)
        self.db.commit()
        return booking

    def pay(self, booking, amount, **more):
        payments = [{"method": "cash", "amount": amount}] if amount else []
        return self.call("POST", "/sales", {"booking_id": str(booking.id), "payments": payments, **more})

    def earned(self):
        return {row["name"]: (row["earned"], row["taken_back"]) for row in self.call("GET", "/commission").json()}


@pytest.fixture()
def salon(client, db_session):
    return Console(client, db_session)


@pytest.fixture()
def pair(salon):
    """Ann cuts and earns 10%. Bea colours and earns 20%."""
    ann, bea = salon.hire("Ann", services=[salon.cut]), salon.hire("Bea", services=[salon.colour])
    ann.commission_percent, bea.commission_percent = 10, 20
    salon.db.commit()
    return ann, bea


@pytest.fixture()
def visit(salon, pair):
    """A cut with Ann and a colour with Bea, going on now."""
    return salon.started((salon.cut, pair[0]), (salon.colour, pair[1]))


def names(answer):
    assert answer.status_code in (200, 201), answer.text
    return [(s["service_name"], s["staff_name"], s["price"]) for s in answer.json()["services"]]


# Booking


def test_the_salon_books_several_services(salon, pair, outbox):
    body = {**CLIENT, "service_id": str(salon.cut.id), "scheduled_at": at("10:00").isoformat(), "more_services": [{"service_id": str(salon.colour.id)}]}
    made = salon.call("POST", "/bookings", body)

    assert names(made) == [("Cut", "Ann", 1500), ("Colour", "Bea", 4000)]
    seen = made.json()
    assert (seen["service_name"], seen["staff_name"], seen["price"], seen["duration_minutes"]) == ("Cut, Colour", "Ann, Bea", 5500, 90)
    [sent] = [message["text"] for message in outbox]
    assert "10:00: Cut with Ann\n10:30: Colour with Bea" in sent
    listed = salon.call("GET", f"/bookings?from_date={DAY}").json()
    assert [[s["service_name"] for s in row["services"]] for row in listed] == [["Cut", "Colour"]]


def test_offered_times_fit_every_service(salon, pair):
    salon.visit("11:00", salon.colour)  # Bea until 12:00
    body = {"services": [{"service_id": str(salon.cut.id)}, {"service_id": str(salon.colour.id)}], "from_date": str(DAY), "days": 1}
    day = salon.call("POST", "/bookings/availability", body).json()["days"][0]
    times = {datetime.fromisoformat(t) for t in day["times"]}

    assert at("09:30") in times and at("11:30") in times
    assert not times & {at("09:45"), at("10:30"), at("11:15"), at("16:00")}


def test_no_more_than_five(salon, pair):
    five_more = [{"service_id": str(salon.cut.id)}] * 5
    body = {**CLIENT, "service_id": str(salon.cut.id), "scheduled_at": at("10:00").isoformat(), "more_services": five_more}
    assert salon.call("POST", "/bookings", body).status_code == 422
    assert salon.call("POST", "/bookings/availability", {"services": []}).status_code == 422


# Changing a visit that is still ahead


def test_a_change_ahead_must_fit(salon, pair):
    booking = salon.visit("10:00", salon.cut)
    salon.visit("10:30", salon.colour)

    refused = salon.change(booking, *booking.services, (salon.colour, None))
    assert refused.status_code == 409 and len(booking.services) == 1
    later = salon.change(booking, *booking.services, (salon.colour, None), start=at("11:00"))
    assert names(later) == [("Cut", "Ann", 1500), ("Colour", "Bea", 4000)] and later.json()["overlaps"] is False
    assert salon.who(booking) == [(pair[0].id, "11:00"), (pair[1].id, "11:30")]


def test_the_client_and_the_log_are_told(salon, pair, outbox):
    booking = salon.visit("10:00", salon.cut, salon.colour)
    assert salon.change(booking, booking.services[1]).json()["email_sent"] is True

    [sent] = [message["text"] for message in outbox]
    assert "changed the services" in sent and "Cut" not in sent
    entry = salon.db.query(AuditEntry).filter_by(action="booking.moved").one()
    assert entry.changes["services"] == ["Cut, Colour", "Colour"]


def test_kept_services_keep_their_price_and_new_ones_have_todays(salon, pair):
    booking = salon.visit("10:00", salon.cut)
    salon.cut.price, salon.cut.duration_minutes, salon.cut.archived = 9000, 120, True
    salon.colour.price = 4500
    salon.db.commit()

    changed = salon.change(booking, *booking.services, (salon.colour, None))
    assert names(changed) == [("Cut", "Ann", 1500), ("Colour", "Bea", 4500)]
    assert changed.json()["duration_minutes"] == 90


def test_the_order_can_change(salon, pair):
    booking = salon.visit("10:00", salon.cut, salon.colour)
    assert names(salon.change(booking, *reversed(booking.services))) == [("Colour", "Bea", 4000), ("Cut", "Ann", 1500)]
    assert (booking.service_id, booking.staff_id) == (salon.colour.id, pair[1].id)


# On the day


def test_a_service_is_added_on_the_day(salon, visit, pair):
    answer = salon.change(visit, *visit.services, (salon.cut, pair[0]))

    assert names(answer) == [("Cut", "Ann", 1500), ("Colour", "Bea", 4000), ("Cut", "Ann", 1500)]
    assert answer.json()["email_sent"] is False  # the client is there
    assert (visit.scheduled_at, visit.ends_at) == (AN_HOUR_AGO, AN_HOUR_AGO + timedelta(hours=2))


def test_a_service_is_taken_away_on_the_day(salon, visit):
    second = visit.services[1].starts_at
    assert names(salon.change(visit, visit.services[1])) == [("Colour", "Bea", 4000)]
    assert (visit.scheduled_at, visit.price) == (second, 4000)  # what is left stays at its time


def test_a_visit_that_has_started_stays_started(salon, pair, outbox):
    """The client is in the chair, so the colour begins now and not when the cut would have ended."""
    start = AN_HOUR_AGO + timedelta(minutes=60)
    booking = salon.started((salon.cut, pair[0]), (salon.colour, pair[1]), start=start)
    assert salon.change(booking, booking.services[1]).status_code == 200
    assert booking.scheduled_at == start and not outbox
    assert salon.call("PATCH", f"/bookings/{booking.id}", {"status": "completed"}).status_code == 200


def test_on_the_day_nothing_is_refused_but_an_overlap_is_told(salon, visit, pair):
    salon.started((salon.cut, pair[0]), start=visit.ends_at + timedelta(minutes=5))
    answer = salon.change(visit, *visit.services, (salon.cut, pair[0]))
    assert answer.status_code == 200 and answer.json()["overlaps"] is True


def test_two_bookings_of_one_stylist_never_start_together(salon, visit, pair):
    """The database refuses it; the salon gets a reason."""
    salon.started((salon.colour, pair[1]), start=visit.scheduled_at)
    answer = salon.change(visit, (salon.colour, pair[1]))
    assert answer.status_code == 409 and "starts at the same time" in answer.json()["detail"]


def test_a_completed_visit_can_be_put_right_but_not_moved(salon, pair):
    booking = salon.started((salon.cut, pair[0]), status="completed")
    assert salon.change(booking, *booking.services, (salon.colour, pair[1])).json()["status"] == "completed"
    assert salon.change(booking, *booking.services, start=at("10:00")).status_code == 409


def test_who_did_it_may_have_left_since(salon, visit, pair):
    pair[0].archived = True
    salon.db.commit()
    assert names(salon.change(visit, visit.services[0])) == [("Cut", "Ann", 1500)]


@pytest.mark.parametrize("status", ["cancelled", "no_show"])
def test_visits_that_did_not_happen_stay_as_they_are(salon, pair, status):
    booking = salon.started((salon.cut, pair[0]), status=status)
    assert salon.change(booking, *booking.services, (salon.colour, pair[1])).status_code == 409


def test_a_paid_visit_keeps_its_services_until_it_is_refunded(salon, visit):
    sale = salon.pay(visit, 5500).json()
    refused = salon.change(visit, visit.services[1])
    assert refused.status_code == 409 and f"receipt {sale['number']}" in refused.json()["detail"]

    salon.call("POST", f"/sales/{sale['id']}/refunds", {"method": "cash", "amount": 5500, "reason": "No cut"})
    assert salon.change(visit, visit.services[1]).status_code == 200
    assert salon.pay(visit, 4000).status_code == 201


def test_only_services_of_this_visit_and_salon(salon, visit, pair):
    other = salon.started((salon.cut, pair[0]), start=AN_HOUR_AGO - timedelta(days=1))
    assert salon.change(visit, other.services[0]).status_code == 409
    assert salon.change(visit, visit.services[0], visit.services[0]).status_code == 409
    assert salon.change(visit, (salon.cut, pair[1])).status_code == 422  # Bea doesn't cut
    foreign = Service(salon_id=_another_salon(salon.db), name="Theirs", category="hair", price=1, duration_minutes=30)
    salon.save(foreign)
    assert salon.change(visit, (foreign, None)).status_code == 422
    assert [part.service_name for part in visit.services] == ["Cut", "Colour"]


def _another_salon(db):
    other = Salon(slug="another", name="Another", category="unisex", address="1 Main St", city="Kandy")
    db.add(other)
    db.commit()
    return other.id


def test_stylists_do_not_change_or_charge(salon, visit, pair):
    headers = {"Authorization": f"Bearer {member_token(salon.salon, 'stylist', pair[0].id)}"}
    for path, body in (
        (f"bookings/{visit.id}/move", {"scheduled_at": visit.scheduled_at.isoformat(), "services": [{"service_id": str(salon.cut.id)}]}),
        ("bookings/availability", {"services": [{"service_id": str(salon.cut.id)}]}),
        ("sales", {"booking_id": str(visit.id), "payments": []}),
    ):
        assert salon.client.post(f"/dashboard/{path}", json=body, headers=headers).status_code == 403


# Payment


def test_a_line_and_commission_for_each_service(salon, visit):
    extras = [{"name": "Toner", "price": 1000, "booked_service_id": str(visit.services[1].id)}, {"name": "Long hair", "price": 500}]
    sale = salon.pay(visit, 7000, extras=extras)

    assert sale.status_code == 201, sale.text
    assert [(i["kind"], i["name"], i["amount"]) for i in sale.json()["lines"]] == [
        ("service", "Cut", 1500), ("extra", "Long hair", 500), ("service", "Colour", 4000), ("extra", "Toner", 1000),
    ]
    assert salon.earned() == {"Ann": (200, 0), "Bea": (1000, 0)}


def test_a_refund_takes_back_from_each_their_part(salon, visit):
    sale = salon.pay(visit, 5500).json()
    refund = lambda amount: salon.call("POST", f"/sales/{sale['id']}/refunds", {"method": "cash", "amount": amount, "reason": "Unhappy"})
    assert refund(2750).status_code == 201
    assert salon.earned() == {"Ann": (150, 75), "Bea": (800, 400)}
    refund(2750)
    assert salon.earned() == {"Ann": (150, 150), "Bea": (800, 800)}


def test_charged_for_what_is_left(salon, visit):
    salon.change(visit, visit.services[1])
    assert salon.pay(visit, 5500).status_code == 422
    assert [line["name"] for line in salon.pay(visit, 4000).json()["lines"]] == ["Colour"]
    assert salon.earned() == {"Bea": (800, 0)}


def test_an_extra_for_a_service_that_is_gone(salon, visit):
    gone = [{"name": "Toner", "price": 100, "booked_service_id": str(uuid.uuid4())}]
    assert salon.pay(visit, 5600, extras=gone).status_code == 409


def _promote(salon, **terms):
    today = localtime.today()
    body = {"name": "New Year", "first_day": str(today - timedelta(days=2)), "last_day": str(today + timedelta(days=7)), **terms}
    made = salon.call("POST", "/promotions", body)
    assert made.status_code == 201, made.text
    return made.json()[0]["id"]


@pytest.mark.parametrize(
    "terms, only, off, earned",
    [
        ({"percent": 50}, None, 2750, {"Ann": (75, 0), "Bea": (400, 0)}),
        ({"percent": 50}, "colour", 2000, {"Ann": (150, 0), "Bea": (400, 0)}),
        ({"amount": 1100}, None, 1100, {"Ann": (120, 0), "Bea": (640, 0)}),
        ({"amount": 9000}, "cut", 1500, {"Bea": (800, 0)}),
    ],
)
def test_a_promotion_looks_at_every_service(salon, visit, terms, only, off, earned):
    promotion = _promote(salon, **terms, **({"service_id": str(getattr(salon, only).id)} if only else {}))
    assert salon.call("GET", f"/sales/offers/{visit.id}").json()["promotions"] == [{"id": promotion, "name": "New Year", "discount": off}]

    sale = salon.pay(visit, 5500 - off, promotion_id=promotion)
    assert sale.status_code == 201 and sale.json()["discount"] == off
    assert {who: sums for who, sums in salon.earned().items() if sums[0]} == earned


def test_a_promotion_leaves_extras_alone(salon, visit):
    extras = [{"name": "Toner", "price": 1000, "booked_service_id": str(visit.services[1].id)}]
    salon.pay(visit, 3750, promotion_id=_promote(salon, percent=50), extras=extras)
    assert salon.earned() == {"Ann": (75, 0), "Bea": (600, 0)}


def test_shares_of_a_promotion_add_up_to_the_cent(salon, pair):
    salon.cut.price = "333.33"
    salon.db.commit()
    booking = salon.started(*[(salon.cut, pair[0])] * 3)
    assert salon.pay(booking, "899.99", promotion_id=_promote(salon, amount="100")).json()["discount"] == 100


def test_a_package_pays_for_one_of_the_services(salon, pair):
    booking = salon.started((salon.cut, pair[0]), (salon.colour, pair[1]), (salon.colour, pair[1]))
    package = salon.call("POST", "/packages", {"name": "Two colours", "service_id": str(salon.colour.id), "visits": 2, "price": "6000", "valid_days": 30})
    salon.call("GET", "/clients")
    client = salon.db.query(ClientRecord).one().id
    body = {"request_id": str(uuid.uuid4()), "package_id": package.json()[0]["id"], "method": "cash"}
    assert salon.call("POST", f"/clients/{client}/packages", body).status_code == 201

    offered = salon.call("GET", f"/sales/offers/{booking.id}").json()["packages"]
    assert [(p["name"], p["left"], p["discount"]) for p in offered] == [("Two colours", 2, 4000)]
    sale = salon.pay(booking, 5500, used_package_id=offered[0]["id"])
    assert sale.status_code == 201 and sale.json()["discount"] == 4000
    assert salon.earned() == {"Ann": (150, 0), "Bea": (800, 0)}  # the other colour
    assert salon.call("GET", f"/clients/{client}/packages").json()[0]["left"] == 1


# Lists and files


def test_the_bookings_file_has_a_line_for_each_service(salon, visit):
    salon.pay(visit, 5500)
    day = lambda moment: str(moment.astimezone(localtime.SALON_TZ).date())
    text = salon.call("GET", f"/reports/bookings.csv?from_date={day(AN_HOUR_AGO)}&to_date={day(visit.ends_at)}").text
    rows = list(csv.DictReader(io.StringIO(text.lstrip("\ufeff"))))

    assert [(r["Service"], r["Stylist"], r["Price"], r["Paid"]) for r in rows] == [("Cut", "Ann", "1500.00", "5500.00"), ("Colour", "Bea", "4000.00", "")]
    assert rows[0]["Reference"] == rows[1]["Reference"] and rows[0]["Time"] != rows[1]["Time"]


def test_client_totals_of_a_stylist_count_their_part(salon, pair):
    salon.started((salon.cut, pair[0]), (salon.colour, pair[1]), (salon.cut, pair[0]), status="completed")
    salon.started((salon.cut, pair[0]), status="completed", start=AN_HOUR_AGO - timedelta(days=1))

    def seen(token):
        headers = {"Authorization": f"Bearer {token}"}
        client = salon.client.get("/dashboard/clients", headers=headers).json()["clients"][0]["id"]
        found = salon.client.get(f"/dashboard/clients/{client}", headers=headers).json()
        history = salon.client.get(f"/dashboard/clients/{client}/bookings", headers=headers).json()["bookings"]
        return found["visits"], found["completed_value"], [b["service_name"] for b in history]

    everything = ["Cut, Colour, Cut", "Cut"]
    assert seen(owner_token(salon.salon)) == (2, 8500, everything)
    assert seen(member_token(salon.salon, "stylist", pair[0].id)) == (2, 4500, everything)
    assert seen(member_token(salon.salon, "stylist", pair[1].id)) == (1, 4000, everything[:1])


def test_the_client_sees_every_service(salon, visit):
    headers = {"X-Booking-Token": token_for(visit.id)}
    seen = salon.client.get("/booking", headers=headers).json()
    assert (seen["service_name"], seen["staff_name"], seen["price"]) == ("Cut, Colour", "Ann, Bea", 5500)
    visit.status = "completed"
    salon.db.commit()
    salon.client.post("/booking/review", json={"rating": 5, "comment": "Lovely"}, headers=headers)
    reviews = salon.client.get(f"/salons/{salon.salon.slug}/reviews").json()["reviews"]
    assert [r["service_name"] for r in reviews] == ["Cut, Colour"]


def test_names_follow_a_stylist_who_takes_over(salon, pair):
    booking = salon.visit("10:00", salon.cut, salon.colour)
    assert booking.staff_name == "Ann, Bea"
    salon.hire("Dan", services=[salon.colour])
    bea = salon.db.get(Staff, pair[1].id)
    bea.services = []
    salon.db.commit()
    moved = salon.call("POST", f"/bookings/{booking.id}/move", {"scheduled_at": at("13:00").isoformat(), "staff_id": None})
    assert moved.json()["staff_name"] == "Ann, Dan"
