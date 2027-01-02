"""CBZ-091: a service with named options, each with its own price and length."""

import uuid

import pytest

from app import personal_data
from app.booking_rules import Part
from app.models import AuditEntry, Booking, Sale, SalonAdmin, ServiceOption
from app.routers.chat import build_system_prompt
from tests.conftest import member_token
from tests.test_schedule import DAY, at
from tests.test_visit_online import CLIENT, clock_of
from tests.test_visits import Visits

SHORT = {"name": "Short hair", "price": 1500, "duration_minutes": 30}
LONG = {"name": "Long hair", "price": 2500, "duration_minutes": 60}


class Menu(Visits):
    def __init__(self, client, db):
        super().__init__(client, db)
        self.ann = self.hire("Ann", services=[self.cut, self.colour])
        assert self.offer(SHORT, LONG).status_code == 200
        self.short, self.long = self.options()

    def offer(self, *options, service=None, **fields):
        body = {"name": "Cut", "category": "hair", "price": 1, "duration_minutes": 5, "options": list(options), **fields}
        answer = self.owner("PATCH", f"/dashboard/services/{(service or self.cut).id}", json=body)
        self.db.expire_all()
        return answer

    def options(self):
        """As the console gets them, to send back."""
        [found] = [s for s in self.owner("GET", "/dashboard/services").json() if s["id"] == str(self.cut.id)]
        return found["options"]

    def free(self, option=None, service=None):
        choice = {"service_id": str((service or self.cut).id), "option_id": option and option["id"]}
        return self.client.post("/salons/salon-1/availability", json={"services": [choice], "from_date": DAY.isoformat(), "days": 1})

    def starts(self, option):
        answer = self.free(option)
        assert answer.status_code == 200, answer.text
        return [clock_of(t) for day in answer.json()["days"] for t in day["times"]]

    def book_option(self, clock, option, **more):
        body = {**CLIENT, "service_id": str(self.cut.id), "option_id": option and option["id"], "scheduled_at": at(clock).isoformat(), **more}
        return self.client.post("/salons/salon-1/bookings", json=body)

    def public(self):
        return next(s for s in self.client.get("/salons/salon-1").json()["services"] if s["name"] == "Cut")


@pytest.fixture()
def salon(client, db_session):
    return Menu(client, db_session)


def test_clients_see_the_options_and_the_lowest_price(salon):
    cut = salon.public()
    assert [{key: option[key] for key in SHORT} for option in cut["options"]] == [SHORT, LONG]
    assert (cut["price"], cut["duration_minutes"]) == (1500, 30)  # not what the form sent
    [found] = salon.client.get("/search", params={"q": "cut"}).json()["salons"]
    assert found["starting_price"] == 1500
    assert found["matching_services"] == [{"name": "Cut", "price": 1500, "has_options": True}]
    prompt = build_system_prompt(salon.db, {"cut": 1})
    assert "Cut (hair, from Rs. 1500.00)" in prompt and "Colour (hair, Rs. 4000.00)" in prompt


def test_free_times_depend_on_the_option(salon):
    assert salon.starts(salon.short)[-1] == "16:30" and salon.starts(salon.long)[-1] == "16:00"
    assert salon.visit("11:00", salon.colour)
    assert "10:30" in salon.starts(salon.short) and "10:30" not in salon.starts(salon.long)
    assert salon.book_option("10:30", salon.long).status_code == 409
    assert salon.book_option("10:30", salon.short).status_code == 201


def test_a_booking_keeps_what_was_chosen(salon, outbox):
    salon.save(SalonAdmin(salon_id=salon.salon.id, email="owner@example.com", password_hash="x"))
    made = salon.book_option("10:00", salon.long)
    assert made.status_code == 201, made.text
    link = {"X-Booking-Token": made.json()["manage_token"]}
    agreed = ("Cut (Long hair)", 2500, 60)

    def seen():
        [part] = salon.client.get("/booking", headers=link).json()["services"]
        return part["service_name"], part["price"], part["duration_minutes"]

    assert seen() == agreed
    assert len(outbox) == 2 and all("Service: Cut (Long hair)\n" in email["text"] and "Rs. 2,500" in email["text"] for email in outbox)
    [copy] = personal_data.booking_details(salon.db, Booking.customer_email == CLIENT["customer_email"])
    assert copy["service"] == "Cut (Long hair)"

    salon.offer(SHORT, {**salon.long, "name": "Very long hair", "price": 9000, "duration_minutes": 120})
    assert seen() == agreed
    assert salon.offer().status_code == 200  # no options any more
    assert seen() == agreed
    moved = salon.client.post("/booking/reschedule", json={"scheduled_at": at("13:00").isoformat()}, headers=link)
    assert moved.status_code == 200 and seen() == agreed


def test_an_option_that_went_cannot_be_booked(salon):
    salon.offer(salon.short, {"name": "Curly hair", "price": 3000, "duration_minutes": 75})
    assert [option["name"] for option in salon.options()] == ["Short hair", "Curly hair"]
    assert salon.options()[0]["id"] == salon.short["id"]  # the same one, so pages that are open still work
    for refused in (salon.free(salon.long), salon.book_option("10:00", salon.long)):
        assert refused.status_code == 422 and "no longer offered" in refused.json()["detail"]
    assert salon.book_option("10:00", salon.short).status_code == 201


def test_an_option_is_needed_and_belongs_to_its_service(salon):
    for refused in (salon.free(), salon.book_option("10:00", None)):
        assert refused.status_code == 422 and refused.json()["detail"] == "Choose an option for Cut."
    assert salon.free(salon.short, service=salon.colour).status_code == 422
    assert salon.book_option("10:00", {"id": str(uuid.uuid4())}).status_code == 422
    assert salon.db.query(Booking).count() == 0


def test_the_salon_books_and_changes_an_option(salon):
    def choice(option, **more):
        return {"service_id": str(salon.cut.id), "option_id": option["id"], **more}

    body = {**CLIENT, **choice(salon.short), "scheduled_at": at("10:00").isoformat()}
    booked = salon.owner("POST", "/dashboard/bookings", json=body).json()
    assert (booked["service_name"], booked["price"]) == ("Cut (Short hair)", 1500)

    kept = {"id": booked["services"][0]["id"], "service_id": str(salon.cut.id)}
    path = f"/dashboard/bookings/{booked['id']}/move"
    salon.offer({**salon.short, "price": 1800}, salon.long)
    both = salon.owner("POST", path, json={"scheduled_at": body["scheduled_at"], "services": [kept, choice(salon.long)]}).json()
    assert both["service_name"] == "Cut (Short hair), Cut (Long hair)" and both["price"] == 1500 + 2500
    swapped = salon.owner("POST", path, json={"scheduled_at": body["scheduled_at"], "services": [choice(salon.long)]}).json()
    assert (swapped["service_name"], swapped["price"], swapped["duration_minutes"]) == ("Cut (Long hair)", 2500, 60)


def test_same_price_and_length_but_another_option_is_a_change(salon):
    salon.offer(salon.short, {**salon.long, "price": 1500, "duration_minutes": 30})
    booking = salon.owner("POST", "/dashboard/bookings", json={
        **CLIENT, "service_id": str(salon.cut.id), "option_id": salon.short["id"], "scheduled_at": at("10:00").isoformat(),
    }).json()
    changed = salon.owner("POST", f"/dashboard/bookings/{booking['id']}/move", json={
        "scheduled_at": booking["scheduled_at"], "services": [{"service_id": str(salon.cut.id), "option_id": salon.long["id"]}],
    }).json()
    assert changed["service_name"] == "Cut (Long hair)"
    entry = salon.db.query(AuditEntry).filter(AuditEntry.action == "booking.moved").one()
    assert entry.changes["services"] == ["Cut (Short hair)", "Cut (Long hair)"]


def test_a_walk_in_pays_for_the_option(salon):
    salon.ann.commission_percent = 10
    salon.db.commit()
    line = {"service_id": str(salon.cut.id), "staff_id": str(salon.ann.id)}
    sale = {"services": [line], "payments": [{"method": "cash", "amount": "2500"}]}
    assert salon.owner("POST", "/dashboard/sales", json=sale).status_code == 422
    line["option_id"] = salon.long["id"]
    answer = salon.owner("POST", "/dashboard/sales", json=sale)
    assert answer.status_code == 201, answer.text
    [item] = salon.db.query(Sale).one().lines
    assert (item.name, item.unit_price, item.commission) == ("Cut (Long hair)", 2500, 250)


def test_the_longest_names_fit_on_a_receipt(salon):
    salon.offer({**SHORT, "name": "s" * 60}, LONG, name="n" * 150)
    line = {"service_id": str(salon.cut.id), "staff_id": str(salon.ann.id), "option_id": salon.options()[0]["id"]}
    answer = salon.owner("POST", "/dashboard/sales", json={"services": [line], "payments": [{"method": "cash", "amount": "1500"}]})
    assert answer.status_code == 201, answer.text


@pytest.mark.parametrize("options", [
    [SHORT],
    [SHORT, {**LONG, "name": " short HAIR "}],
    [{**SHORT, "name": str(n)} for n in range(11)],
    [SHORT, {**LONG, "name": ""}],
    [SHORT, {**LONG, "name": "x" * 61}],
    [SHORT, {**LONG, "price": -1}],
    [SHORT, {**LONG, "duration_minutes": 0}],
])
def test_refused_options(salon, options):
    assert salon.offer(*options).status_code == 422
    assert [option["name"] for option in salon.options()] == ["Short hair", "Long hair"]


def test_an_older_console_leaves_the_options_alone(salon):
    body = {"name": "Haircut", "category": "hair", "price": 1, "duration_minutes": 5}
    answer = salon.owner("PATCH", f"/dashboard/services/{salon.cut.id}", json=body).json()
    assert (answer["name"], answer["price"], answer["duration_minutes"], len(answer["options"])) == ("Haircut", 1500, 30, 2)


def test_a_new_service_with_options(salon):
    body = {"name": "Perm", "category": "hair", "price": 0, "duration_minutes": 5, "options": [LONG, SHORT]}
    made = salon.owner("POST", "/dashboard/services", json=body)
    assert made.status_code == 201, made.text
    assert [option["name"] for option in made.json()["options"]] == ["Long hair", "Short hair"]
    assert (made.json()["price"], made.json()["duration_minutes"]) == (1500, 30)
    assert salon.owner("DELETE", f"/dashboard/services/{made.json()['id']}").status_code == 204
    assert salon.db.query(ServiceOption).count() == 2


def test_options_of_another_service_or_twice_are_refused(salon):
    own = {"name": "Own", "price": 1, "duration_minutes": 5}
    assert salon.offer(salon.short, own, service=salon.colour).status_code == 409
    assert salon.offer(salon.short, {**salon.short, "name": "Again"}).status_code == 409
    salon.db.rollback()
    assert [option["id"] for option in salon.options()] == [salon.short["id"], salon.long["id"]]


def test_who_may_change_options_and_the_log(salon):
    headers = {"Authorization": f"Bearer {member_token(salon.salon, 'stylist', salon.ann.id)}"}
    body = {"name": "Cut", "category": "hair", "price": 1, "duration_minutes": 5, "options": []}
    assert salon.client.patch(f"/dashboard/services/{salon.cut.id}", json=body, headers=headers).status_code == 403
    salon.offer(salon.short, {**salon.long, "price": 12345.67})
    entry = salon.db.query(AuditEntry).filter(AuditEntry.action == "service.changed").order_by(AuditEntry.id.desc()).first()
    assert entry.changes == {"options": ["Short hair 1500.00 (30 min), Long hair 2500.00 (60 min)", "Short hair 1500.00 (30 min), Long hair 12345.67 (60 min)"]}


def test_closing_a_salon_removes_its_options(salon):
    personal_data.erase_salon(salon.db, salon.salon)
    salon.db.commit()
    assert salon.db.query(ServiceOption).count() == 0


def test_without_an_option_a_service_counts_as_its_shortest(salon):
    part = Part.of(salon.cut)
    assert (part.length.total_seconds() / 60, part.price, part.option_name) == (30, 1500, None)
