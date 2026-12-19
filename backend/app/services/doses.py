"""Marking doses taken, whichever way it's reported (S6, S10).

The parent's Telegram button or text, the parent's "I took it" in the app, the
caregiver's "I gave it" and the earner all end up in `mark_taken`, so the rules
are the same everywhere:

- a dose that's waiting (reminded), past its reply window (unconfirmed) or
  wasn't reminded (skipped, or scheduled within the next hour) can become taken
- a dose already taken stays as it was: the first confirmation is kept
- each newly taken dose subtracts its tablets from the stock, once
"""

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.models import DoseEvent, DoseStatus
from app.services import stock

# A dose can be marked taken up to this long before its time (given a bit early).
EARLY_LIMIT = timedelta(hours=1)
VIA = {"telegram", "web_parent", "web_caregiver", "web_earner"}


def can_confirm(dose: DoseEvent, now: datetime) -> bool:
    if dose.status == DoseStatus.scheduled:
        return dose.scheduled_at <= now + EARLY_LIMIT
    return dose.status in (DoseStatus.reminded, DoseStatus.unconfirmed, DoseStatus.skipped)


def mark_taken(db: Session, doses: list[DoseEvent], now: datetime, via: str,
               user_id=None) -> list[DoseEvent]:
    """Mark the doses taken. Returns the ones that changed. Commits."""
    if via not in VIA:
        raise ValueError(f"unknown confirmation channel: {via}")
    changed = [dose for dose in doses if can_confirm(dose, now)]
    for dose in changed:
        dose.status = DoseStatus.taken
        dose.resolved_at = now
        dose.confirmed_via = via
        dose.confirmed_by = user_id
    db.flush()
    for dose in changed:
        stock.subtract_for_dose(db, dose, now)
    db.commit()
    return changed
