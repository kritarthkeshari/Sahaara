"""Exit code 0 while the worker does its round every minute, else 1.

    python -m worker.healthcheck

The worker has no web address to ask, so Railway runs this command next to it and restarts
the worker when it fails (docs/runbook.md). Locally `docker compose ps` shows the result.
"""

import sys
from datetime import UTC, datetime

from app import db as app_db
from app.services import worker_status


def main() -> int:
    try:
        with app_db.SessionLocal() as db:
            worker = worker_status.health(db, datetime.now(UTC))
    except Exception as exc:  # noqa: BLE001 - an unreachable database also means no reminders
        print(f"can't tell: {type(exc).__name__}")
        return 1
    print(f"last round: {worker.last_round_at or 'never'}")
    return 0 if worker.running else 1


if __name__ == "__main__":
    sys.exit(main())
