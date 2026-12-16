"""Logging with personal data masked (guardrail, requirement 6).

Every log line passes through `PiiMaskingFilter` before it's written, so phone
numbers and email addresses never reach the logs, even if a developer logs one
by mistake.

Examples:
    "+919876543210"  ->  "+91******3210"
    "9876543210"     ->  "******3210"
    "a.b@gmail.com"  ->  "[email]"
"""

import logging
import re

# Indian mobile numbers, with or without +91 / 91, and with optional spaces or dashes.
# Captures the country code and the last 4 digits so the masked value is still
# useful for debugging ("which parent was it?") without revealing the number.
_PHONE = re.compile(r"(?<!\d)(\+?91[\s-]?)?([6-9]\d{5})(\d{4})(?!\d)")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
# Telegram bot tokens ("123456:ABC-..."), which appear inside Bot API URLs.
_BOT_TOKEN = re.compile(r"\d{6,}:[A-Za-z0-9_-]{30,}")


def mask_pii(text: str) -> str:
    """Return `text` with phone numbers and emails masked."""

    def _mask_phone(match: re.Match) -> str:
        country = (match.group(1) or "").replace(" ", "").replace("-", "")
        return f"{country}******{match.group(3)}"

    text = _BOT_TOKEN.sub("[bot-token]", text)
    text = _PHONE.sub(_mask_phone, text)
    return _EMAIL.sub("[email]", text)


class PiiMaskingFilter(logging.Filter):
    """Masks personal data in every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        # Build the final message once, mask it, and stop logging from
        # re-formatting it with the original (unmasked) arguments.
        record.msg = mask_pii(record.getMessage())
        record.args = None
        return True


def setup_logging(level: str = "INFO") -> None:
    """Send logs to stdout (Docker and Railway collect them from there)."""
    handler = logging.StreamHandler()
    handler.addFilter(PiiMaskingFilter())
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
    # The HTTP client logs each request URL at INFO, and Telegram Bot API URLs
    # contain the bot token. Keep those quiet (the filter above masks tokens too).
    for noisy in ("httpx", "httpx2", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
