"""CareBridge API: the FastAPI application.

Run in Docker with:  docker compose up api
Interactive API docs: http://localhost:8000/docs
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import RedirectResponse

from app.api import (
    activity,
    chat,
    families,
    health,
    history,
    lab_reports,
    me,
    prescriptions,
    remedies,
    reminders,
    stock,
    telegram,
)
from app.config import Settings, get_settings
from app.logging_config import setup_logging
from app.request_limits import RequestLimits
from app.request_log import RequestLog
from app.security_headers import SecurityHeaders
from app.web_app import WebApp


def docs_for(settings: Settings) -> dict:
    """The interactive docs list every address and what it takes: for development only."""
    if settings.is_development:
        return {}  # at /docs, as usual
    return {"docs_url": None, "redoc_url": None, "openapi_url": None}


settings = get_settings()
setup_logging(settings)

app = FastAPI(title="CareBridge API", version="0.1.0", **docs_for(settings))
app.include_router(health.router)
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

# The layers around the app. The last one added is the outermost, so a request that is
# refused at the door doesn't fill the log. An upload is the file and a little around it.
app.add_middleware(RequestLog)
app.add_middleware(RequestLimits, per_minute=settings.requests_per_minute,
                   max_bytes=settings.max_upload_bytes + 1024 * 1024)
app.add_middleware(SecurityHeaders)


# In production the built React app is copied into app/static (see Dockerfile)
# and served from the same address as the API (web_app.py). In development the folder
# doesn't exist and Vite serves the dashboard instead. Mounted last, so the
# /api routes above always take priority.
_static_dir = Path(__file__).parent / "static"
if _static_dir.is_dir():
    app.mount("/", WebApp(directory=_static_dir, html=True), name="web_app")
else:
    @app.get("/", include_in_schema=False)
    def to_dashboard() -> RedirectResponse:
        """In development, opening the API address sends you to the dashboard."""
        return RedirectResponse(settings.dashboard_url)
