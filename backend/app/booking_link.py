"""The private link that lets a client manage a booking without an account.

The code in the link is the booking's ID plus a signature made with the
server's secret, so it cannot be guessed and nothing extra is stored. Changing
JWT_SECRET_KEY also ends every link already sent.
"""

import base64
import binascii
import hashlib
import hmac
import uuid

from app.config import settings
from app.email import site_link


def _signature(booking_id: uuid.UUID) -> bytes:
    message = b"booking-link\x1f" + booking_id.bytes
    return hmac.new(settings.jwt_secret_key.encode(), message, hashlib.sha256).digest()[:20]


def token_for(booking_id: uuid.UUID) -> str:
    return base64.urlsafe_b64encode(booking_id.bytes + _signature(booking_id)).decode()


def booking_id_from(token: str) -> uuid.UUID | None:
    """The booking this link is for, or None if the link is not genuine."""
    try:
        raw = base64.b64decode(token, altchars=b"-_", validate=True)
    except (binascii.Error, ValueError):
        return None
    if len(raw) != 36:
        return None
    booking_id = uuid.UUID(bytes=raw[:16])
    return booking_id if hmac.compare_digest(raw[16:], _signature(booking_id)) else None


def link_for(booking_id: uuid.UUID) -> str:
    # After the #, so browsers never send it to a server or to other sites.
    return site_link(f"/booking#{token_for(booking_id)}")
