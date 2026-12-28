"""Input types shared by the request schemas."""

import re
from typing import Annotated

from pydantic import AfterValidator, StringConstraints

_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
_PHONE = re.compile(r"\+?[0-9 ().-]+")


def _single_line(value: str) -> str:
    if _CONTROL.search(value):
        raise ValueError("Line breaks are not allowed here")
    return value


def _phone(value: str) -> str:
    if not _PHONE.fullmatch(value) or not 9 <= len(re.sub(r"\D", "", value)) <= 15:
        raise ValueError("Enter a valid phone number, such as 077 123 4567")
    return value


def line(max_length: int):
    """Required single-line text, with outer spaces removed."""
    return Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length), AfterValidator(_single_line)
    ]


Phone = Annotated[str, StringConstraints(strip_whitespace=True, max_length=30), AfterValidator(_phone)]


def _new_password(value: str) -> str:
    if len(value) < 12:
        raise ValueError("Use at least 12 characters")
    if len(value.encode()) > 72:  # bcrypt ignores everything after this
        raise ValueError("That password is too long")
    return value


NewPassword = Annotated[str, AfterValidator(_new_password)]
