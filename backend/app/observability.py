"""Request IDs, structured logs, security headers and error alerts.

Logs are one JSON object per line. They hold the route's pattern, never the
address itself, and for errors the type and the place in the code, never the
message: database errors repeat the values that were being saved.
"""

import json
import logging
import time
import traceback
import uuid
from contextvars import ContextVar
from pathlib import Path

from sqlalchemy.exc import OperationalError, TimeoutError as PoolTimeout
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import settings
from app.email import send as send_email

logger = logging.getLogger(__name__)

request_id: ContextVar[str | None] = ContextVar("request_id", default=None)

BACKEND = Path(__file__).resolve().parent.parent
ALERT_EVERY_SECONDS = 3600
_last_alert: dict[str, float] = {}  # per server instance: a busy hour can send a few more, never a flood


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "message": record.getMessage(),
            "request_id": request_id.get(),
            **getattr(record, "fields", {}),
        }
        return json.dumps(entry)


def configure_logging() -> None:
    app_logger = logging.getLogger("app")
    if not app_logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        app_logger.addHandler(handler)
    app_logger.setLevel(logging.INFO)


def describe(error: BaseException) -> dict:
    """What went wrong and where, leaving out anything a person typed."""
    kinds, current = [], error
    while current is not None and len(kinds) < 5:
        kinds.append(type(current).__name__)
        current = current.__cause__ or current.__context__
    places = []
    for frame in traceback.extract_tb(error.__traceback__):
        path = Path(frame.filename)
        if path.is_relative_to(BACKEND / "app"):
            places.append(f"{path.relative_to(BACKEND)}:{frame.lineno} {frame.name}")
    return {"error": " < ".join(kinds), "where": places}


def _alert(route: str, details: dict) -> None:
    if not settings.alert_email:
        return
    kind = f"{route} {details['error']}"
    now = time.monotonic()
    if now - _last_alert.get(kind, -ALERT_EVERY_SECONDS) < ALERT_EVERY_SECONDS:
        return
    _last_alert[kind] = now
    send_email(
        "error-alert",
        settings.alert_email,
        "Error on the Ceylon Bellezza API",
        ["Something failed on the server. Search the logs for the request ID. The same error is reported at most once an hour."],
        {"Request": route, "Error": details["error"], "Where": (details["where"] or ["unknown"])[-1], "Request ID": request_id.get() or ""},
    )


class ObservabilityMiddleware:
    """Must sit inside the CORS middleware, or browsers could not read its error answers."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        this_request = uuid.uuid4().hex
        request_id.set(this_request)
        started = time.perf_counter()
        status = 500
        answered = False

        async def send_with_headers(message: Message) -> None:
            nonlocal status, answered
            if message["type"] == "http.response.start":
                status, answered = message["status"], True
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = this_request
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                headers["Referrer-Policy"] = "no-referrer"
                if headers.get("content-type", "").startswith("application/json"):
                    # Not on the HTML of /docs and the database panel, which need their own scripts.
                    headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
                    headers.setdefault("Cache-Control", "no-store")
            await send(message)

        def route() -> str:
            return f"{scope['method']} {getattr(scope.get('route'), 'path', '(no route)')}"

        try:
            await self.app(scope, receive, send_with_headers)
        except Exception as error:
            details = describe(error)
            logger.error("unhandled error", extra={"fields": {"route": route(), **details}})
            if answered:
                raise  # too late for a proper answer
            await run_in_threadpool(_alert, route(), details)
            if isinstance(error, (OperationalError, PoolTimeout)):  # the database is away, slow or busy
                code, detail, more = 503, "We're very busy right now. Please try again in a moment.", {"Retry-After": "5"}
            else:
                code, detail, more = 500, "Something went wrong on our side. Please try again.", {}
            answer = JSONResponse({"detail": detail, "request_id": this_request}, status_code=code, headers=more)
            await answer(scope, receive, send_with_headers)
        finally:
            took = round((time.perf_counter() - started) * 1000)
            logger.info("request", extra={"fields": {"route": route(), "status": status, "ms": took}})
