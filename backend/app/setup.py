"""What a salon still has to do before clients can book online.

Worked out from what is saved, each time, with the rules of `Schedule`. So the
list can't disagree with the times that clients are offered.
"""

import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy.orm import Session

from app.booking_rules import Part
from app.localtime import today
from app.models import Salon, Service
from app.schedule import Calendars, Schedule


@dataclass(frozen=True)
class Step:
    name: str
    done: bool
    optional: bool = False
    services: tuple[str, ...] = ()  # the services that still need it


@dataclass(frozen=True)
class Setup:
    online_booking: bool  # the operator can switch it off
    ready: bool  # clients can book at least one service
    steps: tuple[Step, ...]

    @property
    def missing(self) -> list[str]:
        return [step.name for step in self.steps if not step.done and not step.optional]


def setups(db: Session, salons: list[Salon]) -> dict[uuid.UUID, Setup]:
    ids, first_day = [salon.id for salon in salons], today()
    calendars = Calendars(db, ids, first_day, first_day + timedelta(days=6))
    services: dict[uuid.UUID, list[Service]] = defaultdict(list)
    for service in db.query(Service).filter(Service.salon_id.in_(ids), ~Service.archived).order_by(Service.name):
        services[service.salon_id].append(service)
    return {salon.id: _setup(db, salon, services[salon.id], calendars) for salon in salons}


def _setup(db: Session, salon: Salon, services: list[Service], calendars: Calendars) -> Setup:
    first_day, team = today(), calendars.team[salon.id]
    nobody, no_time, ready = [], [], False
    for service in services:
        schedule = Schedule(db, salon, [Part.of(service)], first_day, first_day, calendars=calendars)
        if team and not schedule.has_someone:
            nobody.append(service.name)
        elif not schedule.fits_a_week:
            no_time.append(service.name)
        else:
            ready = True
    has_hours = bool(calendars.opening[salon.id] or calendars.working[salon.id])
    online_booking = salon.has_module("booking")
    return Setup(
        online_booking,
        ready and online_booking,
        (
            Step("profile", bool(salon.phone.strip()), optional=True),  # a phone number helps, but booking works without
            Step("services", bool(services)),
            Step("hours", has_hours and not no_time, services=tuple(no_time) if has_hours else ()),
            # Without a team a salon takes one booking at a time, and that may be all it wants.
            Step("team", bool(team) and not nobody, optional=not team, services=tuple(nobody)),
        ),
    )
