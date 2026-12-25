"""Marking doses taken, whichever way it's reported (S6, S10).

The parent's answer to a reminder (in the app's chat or on Telegram), the parent's
"I took it", the caregiver's "I gave it" and the earner all end up in `mark_taken`,
so the rules are the same everywhere:

- a dose that's waiting (reminded), past its reply window (unconfirmed) or
  wasn't reminded (skipped, or scheduled within the next hour) can become taken
- a dose already taken stays as it was: the first confirmation is kept
- each newly taken dose subtracts its tablets from the stock, once
"""

from collections import Counter
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import DoseEvent, DoseStatus, Parent
from app.services import stock

# A dose can be marked taken up to this long before its time (given a bit early).
EARLY_LIMIT = timedelta(hours=1)
VIA = {"telegram", "web_chat", "web_parent", "web_caregiver", "web_earner"}

# How each dose status counts in the adherence chart and the chat's answers.
DAY_BUCKET = {DoseStatus.taken: "taken", DoseStatus.unconfirmed: "missed",
              DoseStatus.not_taken: "missed", DoseStatus.skipped: "not_sent",
              DoseStatus.scheduled: "pending", DoseStatus.reminded: "pending"}


@dataclass
class DayCounts:
    day: date
    taken: int
    missed: int
    not_sent: int
    pending: int


def adherence_days(db: Session, parent: Parent, today: date, days: int) -> list[DayCounts]:
    """Dose outcomes per day for the `days` days up to `today` (included), oldest first.

    Days are the parent's own days (their time zone). Used by the dashboard's
    chart (api/reminders.py) and by the chat assistant's get_adherence tool.
    """
    zone = ZoneInfo(parent.timezone)
    first = today - timedelta(days=days - 1)
    start = datetime.combine(first, time(0, 0), tzinfo=zone).astimezone(UTC)
    end = datetime.combine(today + timedelta(days=1), time(0, 0), tzinfo=zone).astimezone(UTC)
    rows = db.execute(select(DoseEvent.scheduled_at, DoseEvent.status)
                      .where(DoseEvent.parent_id == parent.id,
                             DoseEvent.scheduled_at >= start, DoseEvent.scheduled_at < end)).all()
    counts = Counter((at.astimezone(zone).date(), DAY_BUCKET[s]) for at, s in rows)
    result = []
    for offset in range(days):
        day = first + timedelta(days=offset)
        result.append(DayCounts(day=day, taken=counts[(day, "taken")],
                                missed=counts[(day, "missed")],
                                not_sent=counts[(day, "not_sent")],
                                pending=counts[(day, "pending")]))
    return result


def can_confirm(dose: DoseEvent, now: datetime) -> bool:
    if dose.status == DoseStatus.scheduled:
        return dose.scheduled_at <= now + EARLY_LIMIT
    return dose.status in (DoseStatus.reminded, DoseStatus.unconfirmed, DoseStatus.skipped)


def mark_taken(db: Session, doses: list[DoseEvent], now: datetime, via: str,
               user_id=None) -> list[DoseEvent]:
    """Mark the doses taken. Returns the ones that changed. Commits."""
    if via not in VIA:
        raise ValueError(f"unknown confirmation channel: {via}")
    # Read the doses again and hold them until the commit. The worker may be marking one
    # missed at this moment, or someone else may be confirming it too.
    db.scalars(select(DoseEvent).where(DoseEvent.id.in_([dose.id for dose in doses]))
               .order_by(DoseEvent.id).with_for_update()
               .execution_options(populate_existing=True)).all()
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
