import uuid
from datetime import date

from pydantic import BaseModel

from app.schemas.booking import BookingStatus, DashboardBookingRead


class ReportRow(BaseModel):
    """One service or one stylist. A walk-in counts as booked and completed."""

    id: uuid.UUID | None  # None for bookings without a stylist
    name: str
    booked: int  # everything but cancelled
    completed: int
    no_shows: int
    value: float  # completed bookings at the prices booked


class ReportDay(BaseModel):
    day: date
    booked: int
    value: float


class Report(BaseModel):
    statuses: dict[BookingStatus, int]
    walk_ins: int  # of the completed ones: paid services without a booking
    value: float
    taken: float  # payments recorded on these days
    refunded: float
    clients: int  # who came
    new_clients: int  # of them, for the first time
    services: list[ReportRow]
    staff: list[ReportRow]
    days: list[ReportDay]


class DayCount(BaseModel):
    day: date
    booked: int


class MemberLoad(BaseModel):
    staff_id: uuid.UUID
    week: int  # the coming 7 days, today included
    completed_30: int


class Overview(BaseModel):
    """What the first page of the console shows."""

    has_bookings: bool
    today: list[DashboardBookingRead]
    coming: int  # the 7 days after today
    coming_pending: int
    pending: list[DashboardBookingRead]  # the next few
    pending_count: int
    statuses_30: dict[BookingStatus, int]
    value_30: float
    clients_30: int
    days: list[DayCount]
    services_90: list[ReportRow]
    team: list[MemberLoad]


class MarketplaceTotals(BaseModel):
    booked: int  # everything but cancelled
    completed: int
    no_shows: int
    value: float  # completed bookings at the prices booked
    salons_with_bookings: int
    new_salons: int


class SalonRow(BaseModel):
    id: uuid.UUID
    name: str
    city: str
    status: str
    booked: int
    completed: int
    no_shows: int
    value: float


class MarketplaceReport(BaseModel):
    active_salons: int  # listed today, whatever the period
    suspended_salons: int
    now: MarketplaceTotals
    before: MarketplaceTotals  # as many days, right before
    salons: list[SalonRow]
