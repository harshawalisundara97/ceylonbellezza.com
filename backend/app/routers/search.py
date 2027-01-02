"""Finding salons by words, place, price and free day."""

from collections import defaultdict
from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import Float, and_, case, cast, func, or_
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import Salon, Service
from app.ratings import ratings, rounded
from app.rate_limit import SEARCH_BY_DAY, client_address, enforce
from app.booking_rules import MOST_DAYS_AHEAD, Part, client_limits
from app.localtime import today
from app.schedule import Calendars, Schedule, has_free_time
from app.schemas.public import CityCount, PublicSalonSummary, SearchedSalon, SearchedService, SearchResponse

router = APIRouter(prefix="/search", tags=["public"])

MATCHES_SHOWN = 3
EARTH_KM = 6371


def _has_words(text, words: list[str]):
    """Every word is somewhere in the text, or all of it is once spaces are left out ("haircut", "Hair Cut")."""
    text = func.lower(text)
    return or_(
        and_(*(text.contains(word, autoescape=True) for word in words)),
        func.replace(text, " ", "").contains("".join(words), autoescape=True),
    )


def _distance(latitude: float, longitude: float):
    """Kilometres in a straight line. NULL for salons without a position."""
    lat, lng = func.radians(Salon.latitude), func.radians(Salon.longitude)
    here_lat, here_lng = func.radians(latitude), func.radians(longitude)
    cosine = func.sin(here_lat) * func.sin(lat) + func.cos(here_lat) * func.cos(lat) * func.cos(lng - here_lng)
    kilometres = EARTH_KM * func.acos(func.least(1.0, func.greatest(-1.0, cosine)))  # rounding can step just outside
    # Said outright, because least and greatest skip NULL.
    return case((and_(Salon.latitude.is_not(None), Salon.longitude.is_not(None)), kilometres))


def _free_that_day(rows: list, day: date, words: list[str], db: Session) -> list:
    if not today() <= day <= today() + timedelta(days=MOST_DAYS_AHEAD):
        return []
    services = defaultdict(list)
    query = db.query(Service).filter(Service.salon_id.in_([row.Salon.id for row in rows]), ~Service.archived)
    for service in query:
        services[service.salon_id].append(service)
    if words:
        # Someone looking for a haircut that day needs time for a haircut. Without any (the salon's
        # own name was searched for), every service counts.
        for (salon_id, service_id) in query.with_entities(Service.salon_id, Service.id).filter(_has_words(Service.name + " " + Service.category, words)):
            services[salon_id, "matching"].append(service_id)
    calendars = Calendars(db, [row.Salon.id for row in rows], day, day)
    found = []
    for row in rows:
        salon = row.Salon
        matching = services.get((salon.id, "matching"))
        offered = [s for s in services[salon.id] if matching is None or s.id in matching]
        if offered and salon.has_module("booking") and has_free_time(Schedule(db, salon, [Part.of(offered[0])], day, day, calendars=calendars), offered, day, client_limits(salon)):
            found.append(row)
    return found


@router.get("", response_model=SearchResponse)
def search(
    request: Request,
    q: str = Query(default="", max_length=100),
    city: str = Query(default="", max_length=100),
    category: Literal["mens", "womens", "unisex"] | None = None,
    min_price: float | None = Query(default=None, ge=0, allow_inf_nan=False),
    max_price: float | None = Query(default=None, ge=0, allow_inf_nan=False),
    free_on: date | None = None,
    latitude: float | None = Query(default=None, ge=-90, le=90, allow_inf_nan=False),
    longitude: float | None = Query(default=None, ge=-180, le=180, allow_inf_nan=False),
    sort: Literal["name", "price-asc", "price-desc", "distance", "rating"] = "name",
    page: int = Query(default=1, ge=1, le=10_000),
    per_page: int = Query(default=12, ge=1, le=50),
    db: Session = Depends(get_db),
):
    near = latitude is not None and longitude is not None
    if sort == "distance" and not near:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Share your location to sort by distance")
    if free_on is not None:
        enforce(db, SEARCH_BY_DAY, client_address(request), message="Too many searches. Please wait a few minutes.")

    prices = (
        db.query(Service.salon_id, func.min(Service.price).label("lowest"))
        .filter(~Service.archived)
        .group_by(Service.salon_id)
        .subquery()
    )
    rated = ratings(db)
    distance = _distance(latitude, longitude) if near else cast(None, Float)
    active = db.query(Salon).outerjoin(prices, prices.c.salon_id == Salon.id).filter(Salon.status == "active")

    found = active.outerjoin(rated, rated.c.salon_id == Salon.id).with_entities(
        Salon, prices.c.lowest, distance.label("distance"), rated.c.rating, rated.c.review_count
    )
    words = q.replace("\x00", " ").lower().split()
    if words:
        offers_it = (
            db.query(Service.id)
            .filter(
                Service.salon_id == Salon.id,
                ~Service.archived,
                _has_words(Salon.name + " " + Salon.city + " " + Service.name + " " + Service.category, words),
            )
            .exists()
        )
        found = found.filter(or_(_has_words(Salon.name + " " + Salon.city, words), offers_it))
    if city.strip():
        found = found.filter(func.lower(Salon.city) == city.replace("\x00", " ").strip().lower())
    if category:
        found = found.filter(Salon.category == category)
    if min_price is not None:
        found = found.filter(prices.c.lowest >= min_price)
    if max_price is not None:
        found = found.filter(prices.c.lowest <= max_price)

    order = {
        "name": [],
        "price-asc": [prices.c.lowest.asc().nulls_last()],
        "price-desc": [prices.c.lowest.desc().nulls_last()],
        "rating": [rated.c.rating.desc().nulls_last(), rated.c.review_count.desc()],
        "distance": [distance.asc().nulls_last()],
    }[sort]
    # The id settles ties, so no salon is on two pages or on none.
    found = found.order_by(*order, func.lower(Salon.name), Salon.id)

    skip = (page - 1) * per_page
    if free_on is not None:
        rows = _free_that_day(found.all(), free_on, words, db)
        total, rows = len(rows), rows[skip : skip + per_page]
    else:
        total, rows = found.order_by(None).count(), found.offset(skip).limit(per_page).all()

    matches = defaultdict(list)
    if words and rows:
        wanted = or_(*(func.lower(Service.name + " " + Service.category).contains(word, autoescape=True) for word in words))
        squashed = _has_words(Service.name + " " + Service.category, words)
        for service in (
            db.query(Service)
            .options(selectinload(Service.options))
            .filter(Service.salon_id.in_([row.Salon.id for row in rows]), ~Service.archived, or_(wanted, squashed))
            .order_by(squashed.desc(), Service.price, Service.name)
        ):
            if len(matches[service.salon_id]) < MATCHES_SHOWN:
                matches[service.salon_id].append(SearchedService(name=service.name, price=float(service.price), has_options=service.has_options))

    lowest, highest = active.with_entities(func.min(prices.c.lowest), func.max(prices.c.lowest)).one()
    cities = active.with_entities(Salon.city, func.count(Salon.id)).group_by(Salon.city).order_by(Salon.city)
    return SearchResponse(
        salons=[
            SearchedSalon(
                **PublicSalonSummary.model_validate(row.Salon).model_dump(exclude={"starting_price"}),
                starting_price=float(row.lowest) if row.lowest is not None else None,
                rating=rounded(row.rating),
                review_count=row.review_count or 0,
                matching_services=matches[row.Salon.id],
                distance_km=round(row.distance, 1) if row.distance is not None else None,
            )
            for row in rows
        ],
        total=total,
        page=page,
        pages=max(1, -(-total // per_page)),
        cities=[CityCount(name=name, count=count) for name, count in cities],
        lowest_price=float(lowest) if lowest is not None else None,
        highest_price=float(highest) if highest is not None else None,
    )
