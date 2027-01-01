from typing import Literal

from pydantic import BaseModel

# Also in the short addresses, in frontend/next.config.mjs.
Source = Literal["poster", "facebook", "instagram", "whatsapp"]


class LinkOpened(BaseModel):
    source: Source


class BookingLink(BaseModel):
    source: Source
    address: str
    opened: int  # in the last 30 days


class BookingLinkKit(BaseModel):
    works: bool  # False while the salon has no public page or takes no online bookings
    links: list[BookingLink]
    # Pictures of the poster's address, as data links.
    code_svg: str
    code_png: str
