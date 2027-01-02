import uuid

from pydantic import BaseModel

from app.schemas.booking_rules import BookingRules
from app.schemas.hours import DayHours
from app.schemas.offer import PublicPackage, PublicPromotion
from app.schemas.service import OptionRead


class PublicSalonSummary(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    category: str
    city: str
    template_settings: dict
    starting_price: float | None = None

    model_config = {"from_attributes": True}


class SearchedService(BaseModel):
    name: str
    price: float  # the lowest, when it has options
    has_options: bool


class SearchedSalon(PublicSalonSummary):
    rating: float | None  # 1 to 5, None without reviews
    review_count: int
    matching_services: list[SearchedService]  # a few that match the words searched for
    distance_km: float | None


class CityCount(BaseModel):
    name: str
    count: int


class SearchResponse(BaseModel):
    salons: list[SearchedSalon]
    total: int
    page: int
    pages: int
    # What there is to choose from: about every active salon, whatever was searched for.
    cities: list[CityCount]
    lowest_price: float | None
    highest_price: float | None


class PublicServiceRead(BaseModel):
    id: uuid.UUID
    name: str
    description: str
    category: str
    price: float  # with options, the lowest price and the shortest length
    duration_minutes: int
    options: list[OptionRead]

    model_config = {"from_attributes": True}


class PublicStaffRead(BaseModel):
    id: uuid.UUID
    name: str
    photo_url: str | None
    bio: str
    service_ids: list[uuid.UUID]

    model_config = {"from_attributes": True}


class PublicGalleryItemRead(BaseModel):
    id: uuid.UUID
    image_url: str
    caption: str

    model_config = {"from_attributes": True}


class PublicSalonDetail(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    category: str
    city: str
    address: str
    phone: str
    latitude: float | None = None
    longitude: float | None = None
    template_settings: dict
    rating: float | None
    review_count: int
    services: list[PublicServiceRead]
    staff: list[PublicStaffRead]
    gallery: list[PublicGalleryItemRead]
    opening_hours: list[DayHours]
    takes_online_bookings: bool
    booking_rules: BookingRules
    content: dict[str, str]
    promotions: list[PublicPromotion]
    packages: list[PublicPackage]
