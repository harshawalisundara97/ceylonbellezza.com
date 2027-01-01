import logging

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.observability import describe

logger = logging.getLogger(__name__)

# The newest migration in alembic/versions. Change it with every migration: a test compares them.
# Written here so that the API does not need the migration files on the server.
DATABASE_REVISION = "a1c4e7b20019"

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
def health_check():
    """Only says that the API itself runs."""
    return {"status": "ok"}


@router.get("/ready")
def readiness_check(response: Response, db: Session = Depends(get_db)):
    """Whether the API can do its work. Public, so it never says more than this."""
    try:
        revisions = db.scalars(text("SELECT version_num FROM alembic_version")).all()
        state = "ready" if revisions == [DATABASE_REVISION] else "database is at another revision"
    except SQLAlchemyError as error:
        logger.error("readiness check failed", extra={"fields": describe(error)})
        state = "database did not answer"
    if state != "ready":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": state, "commit": settings.vercel_git_commit_sha or "unknown"}
