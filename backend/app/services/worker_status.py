"""Is the worker still doing its round every minute?

If the worker stops, no reminder goes out, and nothing on the screen would say so. So it
leaves a sign of life after every round, and three places look at it: the address that is
called from outside (/api/v1/health/worker), the check that restarts a stuck worker
(worker/healthcheck.py), and the family's own pages.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.models import WorkerStatus

# One round a minute: after three without one, something is wrong.
LATE_AFTER = timedelta(minutes=3)


@dataclass
class WorkerHealth:
    running: bool
    last_round_at: datetime | None  # None: it has never run
    took_ms: int | None
    failed_steps: list[str]  # of the last round


def leave_sign(db: Session, now: datetime, took_ms: int, results: dict) -> None:
    """Written at the end of a round, so a round that hangs counts as missing too."""
    failed = [step for step, result in results.items() if result == "error"]
    db.merge(WorkerStatus(id=1, last_tick_at=now, took_ms=took_ms, failed_steps=failed))
    db.commit()


def health(db: Session, now: datetime) -> WorkerHealth:
    row = db.get(WorkerStatus, 1)
    if row is None:
        return WorkerHealth(running=False, last_round_at=None, took_ms=None, failed_steps=[])
    return WorkerHealth(running=now - row.last_tick_at <= LATE_AFTER,
                        last_round_at=row.last_tick_at, took_ms=row.took_ms,
                        failed_steps=row.failed_steps)
