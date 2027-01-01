"""CBZ-080: people choose their first password from a link. No password is ever sent or typed for them."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import jwt
import pytest

from app import invitations
from app.auth import security
from app.models import AuditEntry, Salon, SalonAdmin, Staff
from tests.conftest import member_token, platform_token

EMAIL, PASSWORD = "new@example.com", "a-password-of-my-own"
DETAILS = {"slug": "rose", "name": "Rose", "category": "unisex", "address": "1 Main St", "city": "Galle", "latitude": 6, "longitude": 80}


@pytest.fixture()
def salon(client, db_session):
    salon = Salon(slug="one", name="One", category="unisex", address="1 Main St", city="Colombo")
    db_session.add(salon)
    db_session.commit()
    return salon


@pytest.fixture()
def owner(client, salon):
    headers = {"Authorization": f"Bearer {member_token(salon, 'owner')}"}
    return lambda method, path="", body=None: client.request(method, f"/dashboard/sign-ins{path}", json=body, headers=headers)


@pytest.fixture()
def operator(client, db_session):
    headers = {"Authorization": f"Bearer {platform_token()}"}
    return lambda method, path, body=None: client.request(method, path, json=body, headers=headers)


def _invite(owner):
    response = owner("POST", "", {"email": EMAIL, "role": "manager"})
    assert response.status_code == 201
    return response.json()


def _accept(client, link, password=PASSWORD):
    assert "/reset-password#" in link
    return client.post("/auth/reset-password", json={"token": link.split("#")[1], "new_password": password}).status_code


def _login(client, password=PASSWORD, email=EMAIL):
    return client.post("/auth/salon-admin/login", json={"email": email, "password": password})


def test_an_invited_manager_chooses_a_password_and_signs_in(client, owner, outbox, db_session):
    invited = _invite(owner)

    assert invited["must_change_password"] is True and invited["email_sent"] is True
    assert outbox[0]["to"] == EMAIL and invited["invitation_link"] in outbox[0]["text"]
    assert _accept(client, invited["invitation_link"]) == 200
    assert _login(client).json()["must_change_password"] is False
    assert [e.action for e in db_session.query(AuditEntry).order_by(AuditEntry.id)] == ["sign_in.added", "account.invitation_accepted"]


@pytest.mark.parametrize("password", ["", " ", "a temporary one"])
def test_nobody_can_sign_in_before_the_link_is_used(client, owner, password):
    _invite(owner)

    assert _login(client, password).status_code == 401


def test_the_link_works_once(client, owner):
    link = _invite(owner)["invitation_link"]

    assert _accept(client, link) == 200
    assert _accept(client, link, "someone-elses-password") == 400
    assert _login(client).status_code == 200


def test_the_link_expires(client, owner, monkeypatch):
    monkeypatch.setattr(invitations, "LIFETIME", timedelta(seconds=-1))

    assert _accept(client, _invite(owner)["invitation_link"]) == 400


def test_a_new_link_ends_the_earlier_one(client, owner):
    first = _invite(owner)
    again = owner("POST", f"/{first['id']}/invitation")

    assert again.status_code == 200
    assert _accept(client, first["invitation_link"]) == 400
    assert _accept(client, again.json()["invitation_link"]) == 200


def test_a_new_link_ends_the_old_password_and_sessions(client, owner):
    invited = _invite(owner)
    _accept(client, invited["invitation_link"])
    session = {"Authorization": f"Bearer {_login(client).json()['access_token']}"}

    assert owner("POST", f"/{invited['id']}/invitation").json()["must_change_password"] is True

    assert client.get("/dashboard/bookings", headers=session).status_code == 401
    assert _login(client).status_code == 401


def test_the_link_is_not_a_session(client, owner):
    token = _invite(owner)["invitation_link"].split("#")[1]

    assert client.get("/dashboard/bookings", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_removing_the_sign_in_ends_the_link(client, owner):
    invited = _invite(owner)
    owner("DELETE", f"/{invited['id']}")

    assert _accept(client, invited["invitation_link"]) == 400


def test_an_owner_cannot_invite_themselves_or_another_salon(client, owner, db_session):
    other = Salon(slug="two", name="Two", category="unisex", address="2 Main St", city="Kandy")
    db_session.add(other)
    db_session.commit()
    member_token(other, "manager")
    me = owner("GET").json()[0]["id"]
    theirs = db_session.query(SalonAdmin).filter_by(salon_id=other.id).one().id

    assert owner("POST", f"/{me}/invitation").status_code == 409
    assert owner("POST", f"/{theirs}/invitation").status_code == 404


def test_invitations_are_limited(owner):
    account = _invite(owner)["id"]

    assert [owner("POST", f"/{account}/invitation").status_code for _ in range(20)] == [200] * 19 + [429]


def test_a_new_salons_owner_gets_a_link_and_can_get_another(client, operator, outbox, db_session):
    created = operator("POST", "/admin/salons", {**DETAILS, "admin_email": " New@Example.com"})
    assert created.status_code == 201
    first = created.json()
    assert outbox[0]["to"] == EMAIL and first["invitation_link"] in outbox[0]["text"]

    again = operator("POST", f"/admin/salons/{first['id']}/invitation")

    assert again.status_code == 200 and again.json()["email"] == EMAIL
    assert _accept(client, first["invitation_link"]) == 400
    assert _accept(client, again.json()["invitation_link"]) == 200
    assert operator("POST", f"/admin/salons/{first['id']}/invitation").status_code == 409  # they have a password now
    assert db_session.query(AuditEntry).filter_by(action="sign_in.invited").count() == 1


def test_links_are_never_logged(owner, db_session, caplog):
    token = _invite(owner)["invitation_link"].split("#")[1]

    assert token not in caplog.text
    assert token not in str([(e.target, e.changes) for e in db_session.query(AuditEntry)])


@pytest.mark.parametrize("email", ["nobody@example.com", EMAIL, "member@example.com"])
def test_every_refused_sign_in_does_the_same_work(client, owner, salon, db_session, monkeypatch, email):
    """Otherwise the time it takes tells whether an email has an account. Here: unknown, invited, and with a password."""
    _invite(owner)
    member = SalonAdmin(salon_id=salon.id, email="member@example.com", password_hash="", role="manager", session_version=1)
    member.set_password("something-else-entirely")
    db_session.add(member)
    db_session.commit()
    compared = []
    check = security.bcrypt.checkpw
    monkeypatch.setattr(security.bcrypt, "checkpw", lambda password, stored: check(password, stored) in (True, False) and compared.append(stored[:7]))

    refused = _login(client, "a wrong password", email)

    assert (refused.status_code, refused.json()) == (401, {"detail": "Invalid email or password"})
    assert compared == [b"$2b$12$"]


def test_the_same_link_twice_at_once_works_once(client, owner, own_sessions):
    link = _invite(owner)["invitation_link"]
    with ThreadPoolExecutor(4) as pool:
        answers = list(pool.map(lambda n: _accept(client, link, f"a-long-password-{n}"), range(4)))

    assert sorted(answers) == [200, 400, 400, 400]


def test_a_changed_link_is_refused(client, owner):
    invited = _invite(owner)
    claims = {"sub": invited["id"], "sv": 1, "use": "invitation", "account": "salon", "exp": 4102444800}

    assert _accept(client, "/reset-password#" + jwt.encode(claims, "x" * 32, algorithm="HS256")) == 400
    assert _accept(client, "/reset-password#" + jwt.encode(claims, None, algorithm="none")) == 400


@pytest.mark.parametrize("role", ["manager", "stylist"])
def test_only_owners_invite(client, owner, salon, db_session, role):
    staff = Staff(salon_id=salon.id, name="Amal", bio="")
    db_session.add(staff)
    db_session.commit()
    headers = {"Authorization": f"Bearer {member_token(salon, role, staff.id if role == 'stylist' else None)}"}
    account = _invite(owner)["id"]
    ask = lambda path, body=None: client.post(path, json=body, headers=headers).status_code

    assert ask("/dashboard/sign-ins", {"email": "x@example.com", "role": "owner"}) == 403
    assert ask(f"/dashboard/sign-ins/{account}/invitation") == 403
    assert ask(f"/admin/salons/{salon.id}/invitation") == 401


def test_a_suspended_salons_invitation_opens_nothing(client, owner, salon, db_session):
    link = _invite(owner)["invitation_link"]
    salon.status = "suspended"
    db_session.commit()

    _accept(client, link)
    assert _login(client).status_code == 403
