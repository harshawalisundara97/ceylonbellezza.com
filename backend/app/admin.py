import logging
import time

from fastapi import FastAPI, HTTPException
from sqladmin import Admin, ModelView
from sqladmin.authentication import AuthenticationBackend
from starlette.requests import Request

from app import two_step
from app.auth.security import verify_password
from app.config import Settings
from app.database import engine, SessionLocal
from app.models.admin import PlatformAdmin, SalonAdmin
from app.models.booking import Booking
from app.models.content import ContentBlock
from app.models.gallery import GalleryItem
from app.models.lead import SalonLead
from app.models.salon import Salon
from app.models.service import Service
from app.models.staff import Staff, StaffAvailability
from app.rate_limit import LOGIN_PER_ADDRESS, client_address, enforce, enforce_codes


logger = logging.getLogger(__name__)

SESSION_KEY = "panel_expires_at"


class PlatformAdminAuth(AuthenticationBackend):
    """The session holds only an expiry time, never an API token.

    The form has no field for the authenticator code: it is typed straight after the password.
    """

    def __init__(self, secret_key: str, session_minutes: int) -> None:
        super().__init__(secret_key)
        self.session_seconds = session_minutes * 60

    async def login(self, request: Request) -> bool:
        form = await request.form()
        email, password = str(form.get("username", "")), str(form.get("password", ""))
        db = SessionLocal()
        try:
            enforce(db, LOGIN_PER_ADDRESS, client_address(request), "panel")
            admin = db.query(PlatformAdmin).filter(PlatformAdmin.email == email).first()
            password, code = password[:-6], password[-6:]
            if not admin or not verify_password(password, admin.password_hash):
                return False
            enforce_codes(db, "sign-in", admin.id, admin.session_version)
            db.refresh(admin, with_for_update=True)
            if not two_step.use_app_code(admin, code):
                return False
            db.commit()
        except (HTTPException, two_step.KeyUnreadable):  # an HTTPException means too many attempts
            return False
        finally:
            db.close()
        request.session.clear()
        request.session[SESSION_KEY] = time.time() + self.session_seconds
        return True

    async def logout(self, request: Request) -> bool:
        request.session.clear()
        return True

    async def authenticate(self, request: Request) -> bool:
        return request.session.get(SESSION_KEY, 0) > time.time()


class SalonView(ModelView, model=Salon):
    column_list = [Salon.id, Salon.name, Salon.slug, Salon.city, Salon.category, Salon.status]
    column_searchable_list = [Salon.name, Salon.slug, Salon.city]
    column_sortable_list = [Salon.name, Salon.city, Salon.status, Salon.created_at]
    form_excluded_columns = [Salon.created_at]


class PlatformAdminView(ModelView, model=PlatformAdmin):
    name = "Platform Admin"
    column_list = [PlatformAdmin.id, PlatformAdmin.email]
    column_details_exclude_list = [PlatformAdmin.password_hash, PlatformAdmin.two_step_secret, PlatformAdmin.recovery_codes]
    form_excluded_columns = [*column_details_exclude_list, PlatformAdmin.two_step_used, PlatformAdmin.session_version]


class SalonAdminView(ModelView, model=SalonAdmin):
    name = "Salon Admin"
    column_list = [SalonAdmin.id, SalonAdmin.email, SalonAdmin.salon_id, SalonAdmin.role]
    column_details_exclude_list = [SalonAdmin.password_hash]
    form_excluded_columns = [SalonAdmin.password_hash, SalonAdmin.session_version]


class ServiceView(ModelView, model=Service):
    column_list = [Service.id, Service.name, Service.salon_id, Service.category, Service.price, Service.duration_minutes]
    column_searchable_list = [Service.name, Service.category]


class StaffView(ModelView, model=Staff):
    name = "Staff"
    column_list = [Staff.id, Staff.name, Staff.salon_id]
    column_searchable_list = [Staff.name]


class StaffAvailabilityView(ModelView, model=StaffAvailability):
    name = "Staff Availability"
    column_list = [StaffAvailability.id, StaffAvailability.staff_id, StaffAvailability.day_of_week, StaffAvailability.start_time, StaffAvailability.end_time]


class GalleryItemView(ModelView, model=GalleryItem):
    name = "Gallery Item"
    column_list = [GalleryItem.id, GalleryItem.salon_id, GalleryItem.caption]


class ContentBlockView(ModelView, model=ContentBlock):
    name = "Content Block"
    column_list = [ContentBlock.id, ContentBlock.salon_id, ContentBlock.key]


class BookingView(ModelView, model=Booking):
    column_list = [
        Booking.id,
        Booking.salon_id,
        Booking.customer_name,
        Booking.customer_phone,
        Booking.gender,
        Booking.scheduled_at,
        Booking.status,
    ]
    column_searchable_list = [Booking.customer_name, Booking.customer_phone, Booking.customer_email]
    column_sortable_list = [Booking.scheduled_at, Booking.status]


class SalonLeadView(ModelView, model=SalonLead):
    name = "Salon Lead"
    column_list = [
        SalonLead.id,
        SalonLead.contact_name,
        SalonLead.contact_email,
        SalonLead.status,
        SalonLead.created_at,
    ]
    column_sortable_list = [SalonLead.created_at, SalonLead.status]
    form_excluded_columns = [SalonLead.created_at]


def register_admin(app: FastAPI, settings: Settings) -> None:
    if not settings.enable_sqladmin:
        return
    secret = settings.sqladmin_session_secret
    if len(secret) < 32 or secret == settings.jwt_secret_key:
        # Leave the panel off instead of stopping the whole API over a setting.
        logger.error(
            "The /admin panel stays off: SQLADMIN_SESSION_SECRET needs 32 characters or more "
            "and must differ from JWT_SECRET_KEY"
        )
        return

    auth = PlatformAdminAuth(secret, settings.access_token_expire_minutes)
    admin = Admin(app, engine, authentication_backend=auth)
    for view in (
        SalonView,
        PlatformAdminView,
        SalonAdminView,
        ServiceView,
        StaffView,
        StaffAvailabilityView,
        GalleryItemView,
        ContentBlockView,
        BookingView,
        SalonLeadView,
    ):
        view.can_edit = view.can_delete = settings.sqladmin_allow_edits
        # The form cannot set a password, so an account created here could never sign in.
        view.can_create = settings.sqladmin_allow_edits and view not in (PlatformAdminView, SalonAdminView)
        admin.add_view(view)

