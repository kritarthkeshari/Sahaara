"""Background worker: runs scheduled jobs.

It's the same codebase as the API, started with a different command:
    python -m worker.main

For now `tick()` only logs a heartbeat. Later it will:
  - create upcoming dose events
  - send due reminders and follow-ups
  - mark unanswered doses as unconfirmed and raise alerts
"""

import logging

from apscheduler.schedulers.blocking import BlockingScheduler

from app.config import get_settings
from app.db import database_is_up
from app.logging_config import setup_logging

logger = logging.getLogger("worker")


def tick() -> None:
    """One run of the scheduler loop (every minute)."""
    logger.info("tick: database_up=%s", database_is_up())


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
