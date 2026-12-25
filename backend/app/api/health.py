"""Is the app up? Called from outside, without a login, so nothing here says who uses it.

- GET /health: the API and its database. Railway starts sending people to a new release
  only once this answers 200, and restarts a service that stops answering.
- GET /health/worker: the reminders. Separate, because the API can be fine while the
  worker is not, and restarting the API wouldn't help.
"""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import database_is_up, get_db
from app.services import worker_status

router = APIRouter(prefix="/api/v1", tags=["health"])


@router.get("/health")
def health(response: Response) -> dict:
    """200 when the API and the database are both up, otherwise 503."""
    db_ok = database_is_up()
    if not db_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    # `release` is the commit that's running, to see that a release or a rollback worked.
    return {"status": "ok" if db_ok else "degraded", "database": db_ok,
            "release": get_settings().railway_git_commit_sha[:7] or None}


@router.get("/health/worker")
def worker_health(response: Response, db: Session = Depends(get_db)) -> dict:
    """200 while the worker does its round every minute, otherwise 503."""
    worker = worker_status.health(db, datetime.now(UTC))
    if not worker.running:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": "ok" if worker.running else "late", "last_round_at": worker.last_round_at}
