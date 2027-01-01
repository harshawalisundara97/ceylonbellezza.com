"""CBZ-100: a salon brings its clients and services from a spreadsheet."""

from datetime import datetime, timedelta, timezone

import pytest

from app import client_records
from app.models import AuditEntry, Booking, ClientRecord, Salon, Service, Staff
from tests.conftest import member_token

CLIENTS = "Name,Phone,Email,Notes\nනිමාලි පෙරේරා,077 123 4567,nimali@example.com,Likes tea\nகவிதா,0719876543,,\n"
SERVICES = "Service,Category,Price,Minutes,Description\nHaircut,Hair,\"Rs. 1,500.00\",45 min,Wash and cut\nFacial,Skin,2500,60,\n"


@pytest.fixture()
def salon(db_session):
    salon = Salon(slug="one", name="One", category="unisex", address="1 Main St", city="Colombo")
    db_session.add(salon)
    db_session.flush()
    db_session.add(Staff(salon_id=salon.id, name="Amal", bio=""))
    db_session.commit()
    return salon


@pytest.fixture()
def send(client, salon):
    def _send(kind, text, save=False, role="owner", status=200, to=None):
        answer = client.post(
            f"/dashboard/import/{kind}", json={"text": text, "save": save},
            headers={"Authorization": f"Bearer {member_token(to or salon, role)}"},
        )
        assert answer.status_code == status, answer.text
        return answer.json()

    return _send


@pytest.fixture()
def listed(client, salon):
    def _listed(path="", **params):
        return client.get(f"/dashboard/clients{path}", params=params, headers={"Authorization": f"Bearer {member_token(salon, 'owner')}"}).json()

    return _listed


def counts(answer):
    return answer["new"], answer["known"], len(answer["problems"]), answer["saved"]


def test_checking_saves_nothing(db_session, send):
    assert counts(send("clients", CLIENTS)) == (2, 0, 0, False)
    assert counts(send("services", SERVICES)) == (2, 0, 0, False)
    assert db_session.query(ClientRecord).count() == db_session.query(Service).count() == 0


def test_saved_clients_are_in_the_list(send, listed, outbox):
    assert counts(send("clients", CLIENTS, save=True)) == (2, 0, 0, True)

    found = listed(sort="name")
    assert found["total"] == 2
    nimali = next(c for c in found["clients"] if c["name"] == "නිමාලි පෙරේරා")
    assert (nimali["phone"], nimali["email"], nimali["visits"], nimali["last_visit"]) == ("077 123 4567", "nimali@example.com", 0, None)
    assert {c["name"] for c in found["clients"]} == {"නිමාලි පෙරේරා", "கவிதா"}
    assert listed(q="கவிதா")["total"] == 1
    detail = listed(f"/{nimali['id']}")
    assert detail["notes"] == "Likes tea" and detail["first_seen"] is None
    assert outbox == []  # nobody is written to


def test_the_same_file_twice_adds_nothing(db_session, send):
    for kind, text in (("clients", CLIENTS), ("services", SERVICES)):
        send(kind, text, save=True)
        assert counts(send(kind, text, save=True)) == (0, 2, 0, True)
    assert db_session.query(ClientRecord).count() == db_session.query(Service).count() == 2


def test_one_bad_row_and_nothing_is_saved(db_session, send):
    answer = send("clients", CLIENTS + ",0771112222,,\nAmal,12,,\nKamal,0771112223,not-an-email,\n", save=True)

    assert not answer["saved"] and db_session.query(ClientRecord).count() == 0
    assert [(p["row"], p["column"]) for p in answer["problems"]] == [(4, "Name"), (5, "Phone"), (6, "Email")]
    assert "077 123 4567" in answer["problems"][1]["message"]


def test_bad_services(db_session, send):
    text = SERVICES + "Colour,Hair,free,60,\nPerm,Hair,-5,60,\nTrim,Hair,500,2,\n,Hair,500,30,\nWax,,500,30,\n"
    answer = send("services", text, save=True)

    assert [(p["row"], p["column"]) for p in answer["problems"]] == [
        (4, "Price"), (5, "Price"), (6, "Minutes"), (7, "Name"), (8, "Category"),
    ]
    assert db_session.query(Service).count() == 0


def test_services_are_read_as_people_write_them_and_everyone_does_them(db_session, send):
    send("services", SERVICES, save=True)

    haircut = db_session.query(Service).filter_by(name="Haircut").one()
    assert (float(haircut.price), haircut.duration_minutes, haircut.category, haircut.description) == (1500, 45, "Hair", "Wash and cut")
    assert {s.name for s in db_session.query(Staff).one().services} == {"Haircut", "Facial"}


@pytest.mark.parametrize("mark", [";", "\t"])
def test_other_separators_and_the_mark_excel_adds(send, mark):
    assert counts(send("clients", "\ufeff" + CLIENTS.replace(",", mark)))[:3] == (2, 0, 0)


def test_what_a_spreadsheet_does_to_phone_numbers(db_session, send):
    send("clients", "Name,Mobile\nAmal,771234567\nKamal,'+94771234568\n", save=True)

    assert {r.phone for r in db_session.query(ClientRecord)} == {"0771234567", "+94771234568"}


def test_empty_rows_are_skipped_but_still_counted(send):
    answer = send("clients", "Name,Phone\n\n,\nAmal,12\n")

    assert [p["row"] for p in answer["problems"]] == [4]


def test_a_column_nobody_knows_is_named_and_left_out(send):
    answer = send("clients", "Name,Phone,Agreed to marketing\nAmal,0771234567,yes\n")

    assert answer["ignored_columns"] == ["Agreed to marketing"] and answer["new"] == 1


@pytest.mark.parametrize("text, words", [
    ("", "empty"), ("Name,Phone\n", "no rows"), ("Name,Town\nAmal,Galle\n", "Phone"), ("Amal,0771234567\n", "first row"),
    ("Name,Phone\n" + "Amal,0771234567\n" * 5001, "5,000"),
])
def test_files_that_cannot_be_read(send, text, words):
    assert words in send("clients", text, status=422)["detail"]


def test_repeated_rows(send):
    answer = send("clients", "Name,Phone\nAmal,0771234567\namal,+94 77 123 4567\nKamal,0771234567\n")

    assert (answer["new"], answer["known"]) == (1, 1)
    assert [(p["row"], p["column"]) for p in answer["problems"]] == [(4, "Phone")] and "Row 2" in answer["problems"][0]["message"]


@pytest.fixture()
def visit(db_session, salon):
    """A client who has booked, known by email."""
    service = Service(salon_id=salon.id, name="Cut", category="hair", price=1000, duration_minutes=30)
    db_session.add(service)
    db_session.flush()

    def _visit(**who):
        start = datetime.now(timezone.utc) + timedelta(days=1)
        booking = Booking(
            salon_id=salon.id, service_id=service.id, gender="female", scheduled_at=start, ends_at=start + timedelta(minutes=30), price=1000,
            **{"customer_name": "Jane", "customer_phone": "0771234567", "customer_email": "jane@example.com", **who},
        )
        client_records.attach(db_session, booking)
        db_session.add(booking)
        db_session.commit()
        return booking

    return _visit


def test_clients_who_have_booked_are_not_added_again_or_changed(db_session, send, visit):
    visit()
    answer = send("clients", "Name,Phone,Email,Notes\nJane Silva,0711111111,JANE@example.com,x\njane,+94771234567,,x\n", save=True)

    assert counts(answer) == (0, 2, 0, True)
    record = db_session.query(ClientRecord).one()
    assert (record.name, record.phone, record.notes) == ("Jane", "0771234567", "")


def test_a_later_booking_joins_the_imported_client(db_session, send, listed, visit):
    send("clients", "Name,Phone,Email,Notes\nJane,0771234567,Jane@Example.com,Allergic to ammonia\n", save=True)
    visit()

    found = listed()
    assert found["total"] == 1 and found["clients"][0]["next_visit"]
    assert listed(f"/{found['clients'][0]['id']}")["notes"] == "Allergic to ammonia"


def test_clients_with_a_visit_come_before_imported_ones(send, listed, visit):
    send("clients", CLIENTS, save=True)
    visit()

    assert listed()["clients"][0]["name"] == "Jane"


def test_another_salon_sees_and_matches_nothing(client, db_session, salon, send):
    other = Salon(slug="two", name="Two", category="unisex", address="x", city="Galle")
    db_session.add(other)
    db_session.commit()
    send("clients", CLIENTS, save=True)

    assert counts(send("clients", CLIENTS, to=other)) == (2, 0, 0, False)
    assert client.get("/dashboard/clients", headers={"Authorization": f"Bearer {member_token(other, 'owner')}"}).json()["total"] == 0


def test_who_can_import_and_what_is_logged(client, db_session, salon, send):
    send("clients", CLIENTS, role="stylist", status=403)
    send("clients", CLIENTS, save=True, role="manager")
    send("clients", CLIENTS, save=True)  # nothing new, nothing to log
    assert client.post("/dashboard/import/clients", json={"text": CLIENTS}).status_code == 401

    entry = db_session.query(AuditEntry).filter_by(action="clients.imported").one()
    assert entry.target == "2 clients"


def test_a_stylist_does_not_see_imported_clients(client, db_session, salon, send):
    send("clients", CLIENTS, save=True)
    amal = db_session.query(Staff).one()
    headers = {"Authorization": f"Bearer {member_token(salon, 'stylist', amal.id)}"}

    assert client.get("/dashboard/clients", headers=headers).json()["total"] == 0


def test_an_imported_client_can_be_erased(client, db_session, salon, send, listed):
    send("clients", CLIENTS, save=True)
    who = listed()["clients"][0]["id"]

    assert client.delete(f"/dashboard/clients/{who}", headers={"Authorization": f"Bearer {member_token(salon, 'owner')}"}).status_code == 204
    assert listed()["total"] == 1


def test_five_thousand_clients(db_session, send):
    text = "Name,Phone,Email\n" + "".join(f"Client {n},07{n:08},c{n}@example.com\n" for n in range(5000))

    assert counts(send("clients", text, save=True)) == (5000, 0, 0, True)
    assert db_session.query(ClientRecord).count() == 5000
    assert counts(send("clients", text, save=True)) == (0, 5000, 0, True)
