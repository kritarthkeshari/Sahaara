"""Background worker: runs the reminder rules every minute.

It's the same codebase as the API, started with a different command:
    python -m worker.main

Each tick runs `app.services.reminders.run_tick`: create today's dose events,
queue due reminders and follow-ups, mark unanswered doses unconfirmed (with a
missed-dose alert), and send queued messages.
"""

import logging
from datetime import UTC, datetime

from apscheduler.schedulers.blocking import BlockingScheduler

from app import db as app_db
from app.config import get_settings
from app.logging_config import setup_logging
from app.services import reminders
from app.services.messaging import get_gateway

logger = logging.getLogger("worker")


def tick(now: datetime | None = None) -> None:
    """One run of the scheduler loop (every minute)."""
    if not app_db.database_is_up():
        logger.warning("tick: database is down, skipping")
        return
    now = now or datetime.now(UTC)
    # Looked up at call time (app_db.SessionLocal), so tests can point it at their session.
    with app_db.SessionLocal() as db:
        results = reminders.run_tick(db, get_gateway(), now)
    logger.info("tick: %s", results)


def main() -> None:
    setup_logging(get_settings().log_level)
    scheduler = BlockingScheduler(timezone="UTC")
    # max_instances=1: if one tick is slow, the next one waits instead of overlapping.
    scheduler.add_job(tick, "interval", minutes=1, max_instances=1, coalesce=True)
    logger.info("worker started, ticking every minute")
    tick()  # run once immediately so a fresh start shows up in the logs
    scheduler.start()


if __name__ == "__main__":
    main()
