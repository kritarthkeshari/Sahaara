"""CareBridge API: the FastAPI application.

Run in Docker with:  docker compose up api
Interactive API docs: http://localhost:8000/docs
"""

from pathlib import Path

from fastapi import FastAPI, Response, status
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api import (
    activity,
    chat,
    families,
    history,
    lab_reports,
    me,
    prescriptions,
    remedies,
    reminders,
    stock,
    telegram,
)
from app.config import get_settings
from app.db import database_is_up
from app.logging_config import setup_logging

settings = get_settings()
setup_logging(settings.log_level)

app = FastAPI(title="CareBridge API", version="0.1.0")
app.include_router(families.router)
app.include_router(prescriptions.router)
app.include_router(reminders.router)
app.include_router(telegram.router)
app.include_router(activity.router)
app.include_router(me.router)
app.include_router(stock.router)
app.include_router(chat.router)
app.include_router(lab_reports.router)
app.include_router(history.router)
app.include_router(remedies.router)


@app.get("/api/v1/health")
def health(response: Response) -> dict:
    """Liveness check used by Docker, Railway and CI.

    Returns 200 when the API and the database are both up, otherwise 503.
    """
    db_ok = database_is_up()
    if not db_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": "ok" if db_ok else "degraded", "database": db_ok}


# In production the built React app is copied into app/static (see Dockerfile)
# and served from the same address as the API. In development the folder
# doesn't exist and Vite serves the dashboard instead. Mounted last, so the
# /api routes above always take priority.
_static_dir = Path(__file__).parent / "static"
if _static_dir.is_dir():
    app.mount("/", StaticFiles(directory=_static_dir, html=True), name="dashboard")
else:
    @app.get("/", include_in_schema=False)
    def to_dashboard() -> RedirectResponse:
        """In development, opening the API address sends you to the dashboard."""
        return RedirectResponse(settings.dashboard_url)
