"""Brings a salon's clients and services from a spreadsheet. Nothing is saved unless every row is right."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import insert
from sqlalchemy.orm import Session

from app import audit
from app.auth.dependencies import get_current_salon_admin
from app.booking_rules import lock_salon
from app.client_records import attach_missing, phone_key
from app.database import get_db
from app.models import ClientRecord, ClientRecordKey, Service, Staff, staff_services
from app.schemas.service import ServiceCreateRequest
from app.schemas.spreadsheet import ClientRow, ImportProblem, ImportRequest, ImportResult
from app.spreadsheet import CLIENT_COLUMNS, SERVICE_COLUMNS, Problem, Sheet, Unreadable, client_key, read

router = APIRouter(prefix="/dashboard/import", tags=["import"])

PROBLEMS_SHOWN = 100


def _read(*args) -> Sheet:
    try:
        return read(*args)
    except Unreadable as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))


def _result(sheet: Sheet, new: list, known: int, saved: bool) -> ImportResult:
    problems = sorted(sheet.problems, key=lambda problem: problem.row)
    return ImportResult(
        new=len(new), known=known, problem_count=len(problems), ignored_columns=sheet.ignored_columns, saved=saved,
        problems=[ImportProblem.model_validate(problem) for problem in problems[:PROBLEMS_SHOWN]],
    )


@router.post("/clients", response_model=ImportResult)
def import_clients(payload: ImportRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    """Clients the salon has already are not changed. Nobody is written to, and no agreement to marketing is taken from the file."""
    salon_id = uuid.UUID(admin["salon_id"])
    sheet = _read(payload.text, CLIENT_COLUMNS, ClientRow)
    attach_missing(db, salon_id)
    if payload.save:
        lock_salon(db, salon_id)  # a booking could make the same client meanwhile

    keys = set(db.scalars(db.query(ClientRecordKey.key).filter_by(salon_id=salon_id).statement))
    people = {(name.casefold(), phone_key(phone)) for name, phone in db.query(ClientRecord.name, ClientRecord.phone).filter_by(salon_id=salon_id)}
    new, known, first_row = [], 0, {}
    for row, client in sheet.rows:
        key, person = client_key(client), (client.name.casefold(), phone_key(client.phone))
        if key in first_row and person not in people:
            column = "Email" if client.email else "Phone"
            sheet.problems.append(Problem(row, column, f"Row {first_row[key]} has the same one with another name. Correct or remove one of them."))
        elif key in keys or person in people:
            known += 1
        else:
            new.append((key, client))
            first_row[key] = row
            keys.add(key)
            people.add(person)

    saved = payload.save and not sheet.problems
    if saved and new:
        records = [{"id": uuid.uuid4(), "salon_id": salon_id, **client.model_dump()} for _, client in new]
        db.execute(insert(ClientRecord), records)
        db.execute(insert(ClientRecordKey), [{"salon_id": salon_id, "key": key, "record_id": r["id"]} for (key, _), r in zip(new, records)])
        audit.record(db, admin, "clients.imported", f"{len(new)} {'client' if len(new) == 1 else 'clients'}")
        db.commit()
    return _result(sheet, new, known, saved)


@router.post("/services", response_model=ImportResult)
def import_services(payload: ImportRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    """A service with the same name and category, archived or not, is left as it is."""
    salon_id = uuid.UUID(admin["salon_id"])
    sheet = _read(payload.text, SERVICE_COLUMNS, ServiceCreateRequest)
    if payload.save:
        lock_salon(db, salon_id)  # so sending it twice at once adds nothing twice

    there = {(name.casefold(), category.casefold()) for name, category in db.query(Service.name, Service.category).filter_by(salon_id=salon_id)}
    new, known = [], 0
    for _, service in sheet.rows:
        key = (service.name.casefold(), service.category.casefold())
        if key in there:
            known += 1
        else:
            there.add(key)
            new.append(service)

    saved = payload.save and not sheet.problems
    if saved and new:
        services = [{"id": uuid.uuid4(), "salon_id": salon_id, **service.model_dump()} for service in new]
        db.execute(insert(Service), services)
        # Everyone performs a new service until the owner says otherwise, as in app/routers/services.py.
        links = [{"staff_id": staff_id, "service_id": s["id"]} for (staff_id,) in db.query(Staff.id).filter_by(salon_id=salon_id) for s in services]
        if links:
            db.execute(insert(staff_services), links)
        audit.record(db, admin, "services.imported", f"{len(new)} {'service' if len(new) == 1 else 'services'}")
        db.commit()
    return _result(sheet, new, known, saved)
