"""Who can sign in to a salon's console. For owners only.

Nobody can change or remove their own sign-in here, so a salon always keeps an owner.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import audit, invitations
from app.auth.dependencies import get_salon_owner
from app.booking_rules import lock_salon
from app.database import get_db
from app.models import Salon, SalonAdmin, Staff
from app.rate_limit import INVITATION, enforce
from app.schemas.sign_in import Invited, SignInCreateRequest, SignInRead, SignInRole

router = APIRouter(prefix="/dashboard/sign-ins", tags=["sign-ins"])


@router.get("", response_model=list[SignInRead])
def list_sign_ins(admin: dict = Depends(get_salon_owner), db: Session = Depends(get_db)):
    return db.query(SalonAdmin).filter(SalonAdmin.salon_id == uuid.UUID(admin["salon_id"])).order_by(SalonAdmin.email).all()


def _check_staff(staff_id: uuid.UUID | None, admin: dict, db: Session) -> None:
    if staff_id is None:
        return
    staff = db.get(Staff, staff_id)
    if staff is None or staff.archived or staff.salon_id != uuid.UUID(admin["salon_id"]):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Choose someone from your own team")


def _limit_invitations(admin: dict, db: Session) -> None:
    enforce(db, INVITATION, admin["salon_id"], message="Too many invitations. Please wait an hour and try again.")


def _save_and_invite(account: SalonAdmin, db: Session) -> Invited:
    db.flush()
    invitation = invitations.deliver(db, account, db.get(Salon, account.salon_id).name)
    db.commit()
    return Invited(**SignInRead.model_validate(account).model_dump(), **invitation)


@router.post("", response_model=Invited, status_code=status.HTTP_201_CREATED)
def add_sign_in(payload: SignInCreateRequest, admin: dict = Depends(get_salon_owner), db: Session = Depends(get_db)):
    _limit_invitations(admin, db)
    _check_staff(payload.staff_id, admin, db)
    email = payload.email.strip().lower()
    taken = HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This email already has a sign-in")
    if db.query(SalonAdmin.id).filter(func.lower(SalonAdmin.email) == email).first() is not None:
        raise taken
    account = SalonAdmin(
        salon_id=uuid.UUID(admin["salon_id"]),
        email=email,
        password_hash="",  # they choose it with the invitation
        must_change_password=True,
        role=payload.role,
        staff_id=payload.staff_id,
    )
    db.add(account)
    audit.record(db, admin, "sign_in.added", email, {"role": ["", payload.role]})
    try:
        return _save_and_invite(account, db)
    except IntegrityError:  # added at the same moment
        db.rollback()
        raise taken


def _someone_else(account_id: uuid.UUID, admin: dict, db: Session) -> SalonAdmin:
    # Locked and read again, so two owners can't remove each other at the same moment.
    lock_salon(db, uuid.UUID(admin["salon_id"]))
    me = db.get(SalonAdmin, uuid.UUID(admin["id"]), populate_existing=True)
    if me is None or me.role != "owner":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only owners can do this.")
    account = db.get(SalonAdmin, account_id, populate_existing=True)
    if account is None or account.salon_id != me.salon_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sign-in not found")
    if account.id == me.id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You can't change your own sign-in here.")
    return account


@router.put("/{account_id}/role", response_model=SignInRead)
def change_role(
    account_id: uuid.UUID, payload: SignInRole, admin: dict = Depends(get_salon_owner), db: Session = Depends(get_db)
):
    account = _someone_else(account_id, admin, db)
    _check_staff(payload.staff_id, admin, db)
    account.role, account.staff_id = payload.role, payload.staff_id
    changes = {k: v for k, v in audit.changed_fields(account).items() if k == "role"}
    if db.is_modified(account):
        audit.record(db, admin, "sign_in.role", account.email, changes)
    db.commit()
    db.refresh(account)
    return account


@router.post("/{account_id}/invitation", response_model=Invited)
def invite_again(account_id: uuid.UUID, admin: dict = Depends(get_salon_owner), db: Session = Depends(get_db)):
    """A new link to choose a password. Ends the earlier link, the old password and every session."""
    _limit_invitations(admin, db)
    account = _someone_else(account_id, admin, db)
    invitations.start_over(account)
    audit.record(db, admin, "sign_in.invited", account.email)
    return _save_and_invite(account, db)


@router.delete("/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_sign_in(account_id: uuid.UUID, admin: dict = Depends(get_salon_owner), db: Session = Depends(get_db)):
    account = _someone_else(account_id, admin, db)
    audit.record(db, admin, "sign_in.removed", account.email)
    db.delete(account)
    db.commit()
