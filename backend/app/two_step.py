"""Codes from an authenticator app (RFC 6238), and recovery codes for when the phone is gone.

The app's key has to be readable to check a code, so it is stored encrypted, with a
key made from JWT_SECRET_KEY. When that setting changes, TWO_STEP_PREVIOUS_SECRET
holds the old one, and each key moves to the new one the next time it is used.
Recovery codes are stored only as hashes and do not depend on either.
"""

import base64
import hashlib
import hmac
import logging
import re
import secrets
import time
from urllib.parse import quote, urlencode

import segno
from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from app.config import settings

logger = logging.getLogger(__name__)

STEP_SECONDS = 30
RECOVERY_CODES = 10
ISSUER = "Ceylon Bellezza"


class KeyUnreadable(Exception):
    """The app's key was encrypted with a secret the server no longer has. Recovery codes still work."""


def current_step() -> int:
    return int(time.time()) // STEP_SECONDS


def new_key() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode()


def code_at(key: str, step: int) -> str:
    digest = hmac.new(base64.b32decode(key), step.to_bytes(8, "big"), hashlib.sha1).digest()
    start = digest[-1] & 15
    number = int.from_bytes(digest[start : start + 4], "big") & 0x7FFFFFFF
    return f"{number % 1_000_000:06}"


def matching_step(key: str, code: str, after: int = 0) -> int | None:
    """The time step this code belongs to. Clocks may differ by one step; steps up to `after` were used already."""
    now = current_step()
    for step in (now - 1, now, now + 1):
        if step > after and hmac.compare_digest(code_at(key, step).encode(), _clean(code).encode()):
            return step
    return None


def address(key: str, email: str) -> str:
    """What an authenticator app reads from the picture."""
    return f"otpauth://totp/{quote(ISSUER)}:{quote(email, safe='')}?{urlencode({'secret': key, 'issuer': ISSUER}, quote_via=quote)}"


def picture(text: str) -> str:
    return segno.make(text, micro=False).svg_data_uri(scale=5, border=4, light="#fff")


def _cipher() -> MultiFernet:
    """Encrypts with the current secret, and also reads what the previous one encrypted."""
    used = [secret for secret in (settings.jwt_secret_key, settings.two_step_previous_secret) if secret]
    keys = [hmac.new(secret.encode(), b"two-step key", hashlib.sha256).digest() for secret in used]
    return MultiFernet([Fernet(base64.urlsafe_b64encode(key)) for key in keys])


def encrypt(key: str) -> str:
    return _cipher().encrypt(key.encode()).decode()


def _clean(code: str) -> str:
    return re.sub(r"[\s-]", "", code).upper()


def _hash(recovery_code: str) -> str:
    # A plain hash is enough: the codes are random and far too long to guess.
    return hashlib.sha256(_clean(recovery_code).encode()).hexdigest()


def turn_on(admin, key: str, step: int) -> list[str]:
    """Returns the recovery codes, which cannot be shown again."""
    codes = ["-".join(re.findall("....", base64.b32encode(secrets.token_bytes(10)).decode())) for _ in range(RECOVERY_CODES)]
    admin.two_step_secret = encrypt(key)
    admin.two_step_used = step
    admin.recovery_codes = [_hash(code) for code in codes]
    admin.end_sessions()
    return codes


def turn_off(admin) -> None:
    admin.two_step_secret = None
    admin.recovery_codes = []
    admin.end_sessions()


def use_app_code(admin, code: str) -> bool:
    """Call it with the account's row locked, and save the account after. May raise KeyUnreadable."""
    if admin.two_step_secret is None:
        return False
    try:
        key = _cipher().decrypt(admin.two_step_secret.encode()).decode()
    except InvalidToken:
        logger.error("two-step key cannot be read: was JWT_SECRET_KEY changed without TWO_STEP_PREVIOUS_SECRET?")
        raise KeyUnreadable
    step = matching_step(key, code, after=admin.two_step_used)
    if step is None:
        return False
    admin.two_step_used = step
    admin.two_step_secret = encrypt(key)  # with the current secret, if it was the previous one
    return True


def use_recovery_code(admin, code: str) -> bool:
    """Call it with the account's row locked, and save the account after."""
    hashed = _hash(code)
    if admin.two_step_secret is None or hashed not in admin.recovery_codes:
        return False
    admin.recovery_codes = [other for other in admin.recovery_codes if other != hashed]
    return True
