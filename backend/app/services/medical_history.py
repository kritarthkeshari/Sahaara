"""Rules for the medical history (S15): dates as people remember them, and stopping a medicine.

Partial dates are text: "2015", "2015-03" or "2015-03-10". Nobody remembers the
day a diagnosis was made ten years ago, and storing "2015-01-01" would invent one.
"""

import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.models import AlertStatus, DoseEvent, DoseStatus, Medicine, Parent, User
from app.services import stock

PARTIAL_DATE = re.compile(r"\d{4}(-\d{2}(-\d{2})?)?")


def check_partial_date(value: str, today: date) -> str:
    """The same text back if it's a real date (or month, or year) that isn't in the future."""
    if not PARTIAL_DATE.fullmatch(value):
        raise ValueError("write the date as 2015, 2015-03 or 2015-03-10")
    # Fill in the missing parts only to check it: "2015" -> 2015-01-01.
    try:
        first_day = date.fromisoformat((value + "-01-01")[:10])
    except ValueError as exc:
        raise ValueError(f"{value} isn't a real date") from exc
    if first_day.year < 1900:
        raise ValueError("the year must be 1900 or later")
    if first_day > today:
        raise ValueError(f"{value} is in the future")
    return value


def ends_before_start(since: str | None, until: str | None) -> bool:
    """Compare only the parts both dates have: "2015-06" to "2015" is fine."""
    if since is None or until is None:
        return False
    shared = min(len(since), len(until))
    return until[:shared] < since[:shared]


def end_medicine(db: Session, medicine: Medicine, parent: Parent, user: User,
                 now: datetime) -> None:
    """The family owner says the parent no longer takes this: no more reminders.

    Doses not sent yet are removed. A reminder already sent stays open, because
    the parent may still answer it, and whether they took it is worth knowing.
    The caller commits, so a prescription's approval can stop old medicines and
    add new ones in one step.
    """
    medicine.active = False
    medicine.end_date = now.astimezone(ZoneInfo(parent.timezone)).date()
    db.execute(delete(DoseEvent).where(DoseEvent.medicine_id == medicine.id,
                                       DoseEvent.status == DoseStatus.scheduled))
    alert = stock.open_low_stock_alert(db, medicine)
    if alert is not None:  # nobody needs to buy it any more
        alert.status = AlertStatus.acknowledged
        alert.acknowledged_at = now
        alert.acknowledged_by = user.id
        alert.resolution = "stopped"


def stop_medicine(db: Session, medicine: Medicine, parent: Parent, user: User,
                  now: datetime) -> None:
    end_medicine(db, medicine, parent, user, now)
    db.commit()
