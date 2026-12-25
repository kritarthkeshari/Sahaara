"""Background worker: runs the reminder rules every minute.

It's the same codebase as the API, started with a different command:
    python -m worker.main

  tick           every minute: `app.services.reminders.run_tick` creates today's dose
                 events, queues due reminders and follow-ups, marks unanswered doses
                 unconfirmed (with a missed-dose alert) and sends queued messages
  finish_photos  every minute: reads photos whose reading was cut off
  clean_up       every day: deletes what isn't needed any more

Each job takes a lock first (worker/lock.py), so a second worker never doubles anything.
"""

import logging
import secrets
import signal
import sys
import time
from datetime import UTC, datetime, timedelta

from apscheduler.schedulers.blocking import BlockingScheduler

from app import db as app_db
from app.config import get_settings
from app.logging_config import request_id, setup_logging
from app.models import LabReport, Prescription
from app.services import (
    lab_flow,
    photo_reading,
    prescription_flow,
    reminders,
    request_stats,
    worker_status,
)
from app.services.messaging import get_gateway
from worker.lock import only_one

logger = logging.getLogger("worker")


def new_round(name: str) -> None:
    """The same ID on every log line of this run."""
    request_id.set(f"{name}-{secrets.token_hex(3)}")


def tick(now: datetime | None = None) -> None:
    """One round of the reminder rules."""
    new_round("tick")
    if not app_db.database_is_up():
        logger.warning("tick: database is down, skipping")
        return
    now = now or datetime.now(UTC)
    start = time.perf_counter()
    with only_one("reminders") as mine:
        if not mine:
            logger.warning("tick: another worker is at it, skipping")
            return
        # Looked up at call time (app_db.SessionLocal), so tests can point it at their session.
        with app_db.SessionLocal() as db:
            results = reminders.run_tick(db, get_gateway(), now)
            took = time.perf_counter() - start
            worker_status.leave_sign(db, now + timedelta(seconds=took), round(took * 1000),
                                     results)
    logger.info("tick: %s", results)


def finish_photos(now: datetime | None = None) -> None:
    """Read the photos nobody finished. A job of its own, because reading one can take
    longer than a minute and must never delay a reminder."""
    new_round("photos")
    now = now or datetime.now(UTC)
    with only_one("photos") as mine:
        if not mine:
            return
        for model, flow in ((Prescription, prescription_flow), (LabReport, lab_flow)):
            with app_db.SessionLocal() as db:
                given_up = photo_reading.give_up(db, model, now)
                waiting = photo_reading.left_behind(db, model, now)
            if given_up or waiting:
                logger.warning("%s: finishing %d cut-off readings, giving up on %d",
                               model.__tablename__, len(waiting), given_up)
            for photo_id in waiting:
                flow.run_extraction(photo_id)


def clean_up(now: datetime | None = None) -> None:
    """Delete what has served its purpose."""
    new_round("clean-up")
    with only_one("clean_up") as mine:
        if not mine:
            return
        with app_db.SessionLocal() as db:
            hours = request_stats.delete_old(db, now or datetime.now(UTC))
            db.commit()
    logger.info("clean-up: deleted %d old request counts", hours)


def main() -> None:
    setup_logging(get_settings())
    # Docker and Railway ask a program to stop with this signal. Ending the normal way, instead
    # of being cut off, lets a running round finish below.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))

    scheduler = BlockingScheduler(timezone="UTC")
    rules = {
        "next_run_time": datetime.now(UTC),  # once straight away
        "max_instances": 1,  # never start a job that is still running
        "coalesce": True,  # several missed rounds are made up for by one
        "misfire_grace_time": 60,  # do a late round anyway; by default 1 second late is dropped
    }
    scheduler.add_job(tick, "interval", minutes=1, **rules)
    scheduler.add_job(finish_photos, "interval", minutes=1, **rules)
    scheduler.add_job(clean_up, "interval", days=1, **rules)
    logger.info("worker started, ticking every minute")
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()  # waits for the jobs that are running
        logger.info("worker stopped")


if __name__ == "__main__":
    main()
