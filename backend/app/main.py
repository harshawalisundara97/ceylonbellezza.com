from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.admin import register_admin
from app.config import Settings, settings
from app.job_watch import WatchJobsMiddleware
from app.messages import SendMessagesMiddleware
from app.observability import ObservabilityMiddleware, configure_logging
from app.routers import (
    audit, auth, booking_link, booking_rules, bookings_dashboard, cash, chat, client_account, client_booking, clients_dashboard, content, gallery, health, hours, jobs, leads, offers, finance, products, profile, public, reports_dashboard, reports_operator, reviews, sales, salons, search,
    services, setup, sign_ins, spreadsheet_import, staff, system, tax, time_off, two_step,
)


def create_app(settings: Settings) -> FastAPI:
    # Without an OpenAPI file, FastAPI also turns off /docs and /redoc.
    app = FastAPI(
        title="Ceylon Bellezza API",
        openapi_url="/openapi.json" if settings.enable_api_docs else None,
    )

    configure_logging()
    app.add_middleware(ObservabilityMiddleware)
    app.add_middleware(WatchJobsMiddleware)
    app.add_middleware(SendMessagesMiddleware)  # outside it, so the time in the log is what the visitor waited
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_url],
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )
    app.include_router(health.router)
    app.include_router(leads.router)
    app.include_router(auth.router)
    app.include_router(two_step.router)
    app.include_router(salons.router)
    app.include_router(audit.router)
    app.include_router(system.router)
    app.include_router(setup.router)
    app.include_router(profile.router)
    app.include_router(time_off.router)
    app.include_router(sign_ins.router)
    app.include_router(search.router)
    app.include_router(reviews.public_router)
    app.include_router(reviews.operator_router)
    app.include_router(services.router)
    app.include_router(staff.router)
    app.include_router(hours.router)
    app.include_router(booking_rules.router)
    app.include_router(booking_link.router)
    app.include_router(spreadsheet_import.router)
    app.include_router(gallery.router)
    app.include_router(content.router)
    app.include_router(public.router)
    app.include_router(bookings_dashboard.router)
    app.include_router(client_booking.router)
    app.include_router(clients_dashboard.router)
    app.include_router(sales.router)
    app.include_router(products.router)
    app.include_router(offers.router)
    app.include_router(finance.router)
    app.include_router(cash.router)
    app.include_router(tax.router)
    app.include_router(reports_dashboard.router)
    app.include_router(reports_operator.router)
    app.include_router(client_account.router)
    app.include_router(chat.router)
    app.include_router(jobs.router)

    # Must stay after the routers: the panel is mounted at /admin, and the API
    # routes under /admin/salons and /admin/leads have to match first.
    register_admin(app, settings)

    return app


app = create_app(settings)
