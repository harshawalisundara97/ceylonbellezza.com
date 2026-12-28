import secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app import audit
from app.auth.dependencies import get_current_platform_admin
from app.database import get_db
from app.email import send_owner_invite
from app.models import SalonLead
from app.onboarding import add_salon, find_position
from app.rate_limit import PARTNER_FORM, client_address, enforce
from app.schemas.lead import LeadApproveRequest, LeadCreateRequest, LeadRead, LeadRejectRequest
from app.schemas.salon import SalonRead

router = APIRouter(tags=["leads"])


@router.post("/leads", response_model=LeadRead, status_code=status.HTTP_201_CREATED)
def create_lead(payload: LeadCreateRequest, request: Request, db: Session = Depends(get_db)):
    enforce(db, PARTNER_FORM, client_address(request))
    lead = SalonLead(**payload.model_dump())
    db.add(lead)
    db.commit()
    db.refresh(lead)
    return lead


@router.get("/admin/leads", response_model=list[LeadRead], dependencies=[Depends(get_current_platform_admin)])
def list_leads(db: Session = Depends(get_db)):
    return db.query(SalonLead).order_by(SalonLead.created_at.desc()).all()


def _pending_lead(db: Session, lead_id: uuid.UUID, lock: bool = False) -> SalonLead:
    query = db.query(SalonLead).filter(SalonLead.id == lead_id)
    if lock:
        # Two operators answering at once: the second waits, then sees the first answer.
        query = query.populate_existing().with_for_update()
    lead = query.first()
    if lead is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found")
    if lead.status != "pending":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Lead has already been processed")
    return lead


@router.patch("/admin/leads/{lead_id}/status", response_model=LeadRead)
def update_lead_status(
    lead_id: uuid.UUID,
    payload: LeadRejectRequest,
    admin: dict = Depends(get_current_platform_admin),
    db: Session = Depends(get_db),
):
    if payload.status != "rejected":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This endpoint only accepts status 'rejected'; use the approve endpoint to approve a lead",
        )
    lead = _pending_lead(db, lead_id, lock=True)
    lead.status = payload.status
    audit.record(db, admin, "partner_request.declined", str(lead.id))
    db.commit()
    db.refresh(lead)
    return lead


@router.post("/admin/leads/{lead_id}/approve")
def approve_lead(
    lead_id: uuid.UUID,
    payload: LeadApproveRequest,
    admin: dict = Depends(get_current_platform_admin),
    db: Session = Depends(get_db),
):
    _pending_lead(db, lead_id)
    position = find_position(payload)  # may ask Google, so before anything is locked

    lead = _pending_lead(db, lead_id, lock=True)
    temp_password = secrets.token_urlsafe(12)
    salon = add_salon(db, payload, position, lead.contact_email, temp_password)
    lead.status = "approved"
    audit.record(db, admin, "partner_request.approved", salon.name, salon_id=salon.id)
    db.commit()  # the salon, its owner and the answer are saved together or not at all
    db.refresh(salon)

    email_sent = send_owner_invite(lead.contact_email, temp_password, salon.name)

    return {
        **SalonRead.model_validate(salon).model_dump(mode="json"),
        "email_sent": email_sent,
        "temporary_password": temp_password,
    }
