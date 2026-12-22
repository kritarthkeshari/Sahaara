"""Local development: fetch Telegram updates by long polling (no public URL needed).

    docker compose --profile telegram up bot

It doesn't start while Telegram is switched off (MESSAGING_BACKEND=chat).

In production Telegram calls the webhook instead (POST /api/v1/webhooks/telegram);
both hand each update to the same `replies.handle_update`. Telegram refuses
polling while a webhook is set, so use one or the other.
"""

import logging
import time
from datetime import UTC, datetime

from app import db as app_db
from app.config import get_settings
from app.logging_config import setup_logging
from app.services import replies
from app.services.messaging import GatewayError, TelegramGateway

logger = logging.getLogger("telegram_poll")


def poll_once(gateway: TelegramGateway, offset: int | None) -> int | None:
    """Fetch and handle one batch. Returns the next offset (last update_id + 1)."""
    for update in gateway.get_updates(offset):
        try:
            with app_db.SessionLocal() as db:
                result = replies.handle_update(db, update, gateway, datetime.now(UTC))
            logger.info("update %s: %s", update.get("update_id"), result)
        except Exception:  # noqa: BLE001 - one bad update must not stop the bot
            logger.exception("update %s failed", update.get("update_id"))
        offset = update["update_id"] + 1  # acknowledged even if it failed: no endless retry
    return offset


def main() -> None:
    settings = get_settings()
    setup_logging(settings.log_level)
    if not settings.telegram_on:
        raise SystemExit("Telegram is switched off (MESSAGING_BACKEND=chat in .env)")
    if not settings.telegram_bot_token:
        raise SystemExit("TELEGRAM_BOT_TOKEN is not set (see .env.example)")
    gateway = TelegramGateway(settings.telegram_bot_token)
    logger.info("polling Telegram for updates")
    offset = None
    while True:
        try:
            offset = poll_once(gateway, offset)
        except GatewayError as exc:
            logger.warning("polling failed: %s; retrying in 5s", exc)
            time.sleep(5)


if __name__ == "__main__":
    main()
