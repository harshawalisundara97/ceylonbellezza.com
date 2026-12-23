import base64
import hashlib
import hmac
import json
import time

import jwt
import pytest

from app.auth.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.config import settings
from app.models import PlatformAdmin


def _claims(**changes):
    claims = {"sub": "admin-1", "role": "platform_admin", "exp": int(time.time()) + 600, **changes}
    return {name: value for name, value in claims.items() if value is not None}


def _build_token(claims, algorithm="HS256", key=None, digest=hashlib.sha256):
    """Build a token by hand, so the tests do not rely on the library they check."""

    def encode(raw: bytes) -> str:
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()

    header = encode(json.dumps({"alg": algorithm, "typ": "JWT"}).encode())
    body = f"{header}.{encode(json.dumps(claims).encode())}"
    if algorithm.lower() == "none":
        return f"{body}."
    signature = hmac.new((key or settings.jwt_secret_key).encode(), body.encode(), digest).digest()
    return f"{body}.{encode(signature)}"


def _with_changed_claims(token, **changes):
    header, body, signature = token.split(".")
    claims = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    changed = base64.urlsafe_b64encode(json.dumps({**claims, **changes}).encode()).rstrip(b"=").decode()
    return f"{header}.{changed}.{signature}"


def test_hash_and_verify_password():
    hashed = hash_password("correct-horse")
    assert hashed != "correct-horse"
    assert verify_password("correct-horse", hashed) is True
    assert verify_password("wrong-password", hashed) is False


def test_same_password_gets_a_different_hash_each_time():
    assert hash_password("correct-horse") != hash_password("correct-horse")


# Published hashes from passlib 1.7.4's own test suite, the library used before.
@pytest.mark.parametrize(
    "password, old_hash",
    [
        ("U*U*U", "$2a$05$XXXXXXXXXXXXXXXXXXXXXOAcXxm9kjPGEMsLznoKqmqw7tc8WCx4a"),
        ("abc", "$2a$10$WvvTPHKwdBJ3uk0Z37EMR.hLA2W6N9AEBhEgrAOljy2Ae5MtaSIUi"),
        ("\u0451", "$2y$05$6bNw2HLQYeqHYyBfLMsv/OUcZd0LKP39b87nBw3.S2tVZSqiQX6eu"),
        (
            "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789chars after 72 are ignored",
            "$2a$05$abcdefghijklmnopqrstuu5s2v8.iXieOjg/.AySBTTZIIVFJeBui",
        ),
    ],
)
def test_passwords_saved_before_the_library_change_still_work(password, old_hash):
    assert verify_password(password, old_hash) is True
    assert verify_password("x" + password, old_hash) is False


@pytest.mark.parametrize("password", ["x" * 100, "මුරපදය" * 10, ""])
def test_long_and_unusual_passwords_do_not_cause_errors(password):
    assert verify_password(password, hash_password(password)) is True


@pytest.mark.parametrize("stored", ["", "disabled", "$2b$12$tooshort", "$argon2id$v=19$m=1,t=1,p=1$YWJj$YWJj"])
def test_a_damaged_hash_never_matches(stored):
    assert verify_password("disabled", stored) is False


def test_old_hash_can_sign_in(client, db_session):
    db_session.add(
        PlatformAdmin(
            email="team@example.com", password_hash="$2a$10$WvvTPHKwdBJ3uk0Z37EMR.hLA2W6N9AEBhEgrAOljy2Ae5MtaSIUi"
        )
    )
    db_session.commit()
    response = client.post("/auth/platform-admin/login", json={"email": "team@example.com", "password": "abc"})
    assert response.status_code == 200


def test_create_and_decode_token():
    token = create_access_token({"sub": "abc-123", "role": "salon_admin", "salon_id": "salon-1"})
    payload = decode_access_token(token)
    assert payload["sub"] == "abc-123"
    assert payload["role"] == "salon_admin"
    assert payload["salon_id"] == "salon-1"


def test_a_standard_token_from_another_library_is_accepted():
    # People signed in during the library change keep their session.
    assert decode_access_token(_build_token(_claims()))["sub"] == "admin-1"


def bad_tokens():
    good = _build_token(_claims())
    return {
        "not a token": "not-a-real-token",
        "empty parts": "..",
        "no signature": good.rsplit(".", 1)[0] + ".",
        "alg none": _build_token(_claims(), algorithm="none"),
        "alg None": _build_token(_claims(), algorithm="None"),
        "wrong algorithm": _build_token(_claims(), algorithm="HS512", digest=hashlib.sha512),
        "wrong key": _build_token(_claims(), key="another-secret-key-that-is-long-enough"),
        "changed claims": _with_changed_claims(_build_token(_claims(role="salon_admin")), role="platform_admin"),
        "expired": _build_token(_claims(exp=int(time.time()) - 1)),
        "no expiry": _build_token(_claims(exp=None)),
        "bad expiry": _build_token(_claims(exp="tomorrow")),
        "no subject": _build_token(_claims(sub=None)),
    }


@pytest.mark.parametrize("name", list(bad_tokens()))
def test_bad_tokens_are_rejected(client, name):
    token = bad_tokens()[name]
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(token)
    response = client.get("/admin/salons", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_a_token_expires_after_the_configured_time(monkeypatch):
    monkeypatch.setattr(settings, "access_token_expire_minutes", -1)
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(create_access_token({"sub": "admin-1"}))
