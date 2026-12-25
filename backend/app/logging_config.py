"""Logging: one line per event, with personal data masked (guardrail, requirement 6).

Masking is the last step before a line is written, so it covers all of it: the message,
the values put into it, and the details of an error. Examples:

    "+919876543210"  ->  "+91******3210"
    "+14155550100"   ->  "+******0100"
    "a.b@gmail.com"  ->  "[email]"

A pattern can find a phone number but not a name, and the text of an error often repeats
values ("Key (name)=(...) already exists"). So in production an error is logged as its type
and the places in our code it went through, never its text.

    development   readable text with the whole error (made-up data, on your own machine)
    production    JSON, one object per line, which Railway can search by field
"""

import json
import logging
import re
import sys
import traceback
from contextvars import ContextVar
from datetime import UTC, datetime
from pathlib import Path
from types import TracebackType

from app.config import Settings

# Which request, or which run of the worker, is being handled right now. Every line written
# meanwhile carries it, so one ID finds everything that happened for one click. A context
# variable has its own value in each request, even when several run at the same time.
request_id: ContextVar[str | None] = ContextVar("request_id", default=None)

# Indian mobile numbers, with or without +91, 91 or 0 in front, and with the usual spaces or
# dashes. The country code and the last 4 digits stay, so the masked value still helps with
# debugging ("which parent was it?") without revealing the number.
_INDIAN_PHONE = re.compile(r"(?<!\d)(\+?91[\s-]?|0)?[6-9]\d{4}[\s-]?\d(\d{4})(?!\d)")
# Any other number written with a plus: family members often live abroad.
_OTHER_PHONE = re.compile(r"\+\d{4,11}(\d{4})(?!\d)")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
# Telegram bot tokens ("123456:ABC-..."), which appear inside Bot API URLs.
_BOT_TOKEN = re.compile(r"\d{6,}:[A-Za-z0-9_-]{30,}")

# Where our own code lives: /app/ inside Docker. The libraries are elsewhere.
_CODE_DIR = str(Path(__file__).resolve().parents[1]) + "/"

# Libraries whose lines would be too much, or would say too much. The HTTP client writes the
# address of each call, which holds the bot token for Telegram, and at DEBUG the Anthropic
# library writes whole prompts. The web server's line per request is replaced by our own
# (app/request_log.py), and the scheduler's by what the worker says about each job.
_QUIET = ("uvicorn.access", "apscheduler", "httpx", "httpx2", "httpcore", "httpcore2",
          "anthropic", "python_multipart")


def mask_pii(text: str) -> str:
    """Return `text` with phone numbers, emails and bot tokens masked."""

    def _mask_indian(match: re.Match) -> str:
        country = (match.group(1) or "").replace(" ", "").replace("-", "")
        return f"{country}******{match.group(2)}"

    text = _BOT_TOKEN.sub("[bot-token]", text)
    text = _INDIAN_PHONE.sub(_mask_indian, text)
    text = _OTHER_PHONE.sub(r"+******\1", text)
    return _EMAIL.sub("[email]", text)


def error_type(error: BaseException | None) -> str:
    """An error and what caused it, by type only: "IntegrityError from UniqueViolation"."""
    names = []
    while error is not None:
        names.append(type(error).__name__)
        error = error.__cause__
    return " from ".join(names)


def error_places(tb: TracebackType | None) -> list[str]:
    """The lines of our own code an error went through, the last one being where it came
    from: "app/services/stock.py:41 record_refill". If it never touched our code, the one
    line where it was raised."""
    steps = traceback.extract_tb(tb)
    ours = [s for s in steps if s.filename.startswith(_CODE_DIR)]
    return [f"{s.filename.removeprefix(_CODE_DIR)}:{s.lineno} {s.name}" for s in ours or steps[-1:]]


class TextFormatter(logging.Formatter):
    """Development: easy to read, with the whole error."""

    def __init__(self) -> None:
        super().__init__("%(asctime)s %(levelname)s %(name)s%(tag)s: %(message)s")

    def format(self, record: logging.LogRecord) -> str:
        current = request_id.get()
        record.tag = f" [{current}]" if current else ""
        return mask_pii(super().format(record))


class JsonFormatter(logging.Formatter):
    """Production: one JSON object per line. `extra={"fields": {...}}` adds fields to it."""

    def format(self, record: logging.LogRecord) -> str:
        line = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname.lower(),
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": request_id.get(),
            **getattr(record, "fields", {}),
        }
        if record.exc_info:
            _, error, tb = record.exc_info
            line["error"] = error_type(error)
            line["where"] = error_places(tb)
        return mask_pii(json.dumps(line, ensure_ascii=False))


def log_crash(kind: type[BaseException], error: BaseException, tb: TracebackType | None) -> None:
    """An error nothing caught, which stops the program. Python would print it unmasked."""
    logging.getLogger("crash").critical("stopped by an error", exc_info=(kind, error, tb))


def setup_logging(settings: Settings) -> None:
    """Send every line to stdout, masked. Docker and Railway collect it from there (Railway
    marks everything on stderr as an error)."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(TextFormatter() if settings.is_development else JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(settings.log_level)

    # The web server (uvicorn) brings its own handlers, which would write past the masking.
    # Without them its lines go through ours.
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logging.getLogger(name).handlers = []
        logging.getLogger(name).propagate = True
    for name in _QUIET:
        logging.getLogger(name).setLevel(logging.WARNING)

    sys.excepthook = log_crash
