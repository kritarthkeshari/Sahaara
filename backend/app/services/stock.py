"""Medicine stock (S11): what's left, how much was used, days left, and the low-stock rule.

Every number comes from recorded data, nothing is estimated by AI:

  left        the sum of the medicine's stock entries (refills add, counts
              correct, each dose marked taken subtracts), never shown below 0
  per day     units per dose x doses per day from the schedule (a weekly
              medicine counts 1/7 per scheduled day). Units per dose is 1 when
              the prescription didn't say; the dashboard marks it as assumed.
  days left   left / per day, rounded down
  used        tablets taken since the last refill or count

Low stock is a rule: days left <= `low_stock_days` raises one alert per
medicine to the earner and caregivers, and a refill that brings it back above
closes that alert. A medicine with no entries at all isn't tracked.
"""

import math
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import (
    Alert,
    AlertKind,
    AlertStatus,
    DoseEvent,
    Frequency,
    Medicine,
    MessageKind,
    OutboundMessage,
    Parent,
    StockEntry,
    StockReason,
    User,
)
from app.services.accounts import family_members


def units_per_dose(medicine: Medicine) -> Decimal:
    return Decimal(medicine.units_per_dose) if medicine.units_per_dose else Decimal(1)


def daily_use(medicine: Medicine) -> Decimal | None:
    """Units used per day, or None when it can't be known (as-needed, no schedule)."""
    if medicine.frequency == Frequency.as_needed or not medicine.schedules:
        return None
    doses_per_day = sum(Decimal(1) if not s.days_of_week else Decimal(len(s.days_of_week)) / 7
                        for s in medicine.schedules)
    return units_per_dose(medicine) * doses_per_day


def balance(db: Session, medicine_id) -> Decimal | None:
    """Units left, or None if the medicine's stock isn't tracked."""
    count, total = db.execute(
        select(func.count(StockEntry.id), func.coalesce(func.sum(StockEntry.change), 0))
        .where(StockEntry.medicine_id == medicine_id)).one()
    return Decimal(total) if count else None


def days_left(left: Decimal, per_day: Decimal | None) -> int | None:
    if per_day is None or per_day <= 0:
        return None
    # Round to 6 places before flooring. A weekly dose is 1/7 of a unit a day,
    # which a Decimal can't hold exactly, so 4 weekly capsules came out as
    # 27.999... days and floored to 27 instead of 28.
    return max(0, math.floor(round(left / per_day, 6)))


def label(medicine: Medicine) -> str:
    return f"{medicine.name} {medicine.strength or ''}".strip()


def add_entry(db: Session, medicine: Medicine, change: Decimal, reason: StockReason,
              now: datetime, user: User | None = None, dose: DoseEvent | None = None,
              entry_id: uuid.UUID | None = None) -> StockEntry:
    # created_at is set from `now` (not the database clock) so entries made in
    # one transaction still keep their order.
    entry = StockEntry(id=entry_id or uuid.uuid4(), medicine_id=medicine.id, change=change,
                       reason=reason, created_at=now,
                       created_by=user.id if user else None,
                       dose_event_id=dose.id if dose else None)
    db.add(entry)
    db.flush()
    return entry


def subtract_for_dose(db: Session, dose: DoseEvent, now: datetime) -> StockEntry | None:
    """A dose was taken: subtract its units, once, if the medicine's stock is tracked."""
    medicine = db.get(Medicine, dose.medicine_id)
    if balance(db, medicine.id) is None:
        return None
    already = db.scalar(select(StockEntry.id).where(StockEntry.dose_event_id == dose.id))
    if already:
        return None
    entry = add_entry(db, medicine, -units_per_dose(medicine), StockReason.dose_taken, now,
                      dose=dose)
    check_low_stock(db, medicine, now)
    return entry


def open_low_stock_alert(db: Session, medicine: Medicine) -> Alert | None:
    return db.scalar(select(Alert).where(Alert.kind == AlertKind.low_stock,
                                         Alert.status == AlertStatus.open,
                                         Alert.details["medicine_id"].astext == str(medicine.id)))


def check_low_stock(db: Session, medicine: Medicine, now: datetime) -> Alert | None:
    """Raise the low-stock alert if it's due and not raised already. Returns the new alert."""
    left = balance(db, medicine.id)
    days = days_left(max(left, Decimal(0)), daily_use(medicine)) if left is not None else None
    if days is None or days > get_settings().low_stock_days:
        return None
    if open_low_stock_alert(db, medicine) is not None:
        return None
    parent = db.get(Parent, medicine.parent_id)
    units = float(max(left, Decimal(0)))
    alert = Alert(family_id=parent.family_id, parent_id=parent.id, kind=AlertKind.low_stock,
                  details={"medicine_id": str(medicine.id), "medicine": label(medicine),
                           "units_left": units, "days_left": days},
                  created_at=now)
    db.add(alert)
    db.flush()
    params = {"parent_name": parent.name, "medicine": label(medicine), "days_left": days,
              "units_left": f"{units:g}"}
    # Queued, not sent at once: it isn't urgent, and the worker sends it within a minute.
    for member in family_members(db, parent.family_id, reachable_only=True):
        db.add(OutboundMessage(member_id=member.id, kind=MessageKind.alert,
                               template="low_stock_alert", params=params, alert_id=alert.id))
    return alert


def close_low_stock_if_refilled(db: Session, medicine: Medicine, user: User | None,
                                now: datetime) -> None:
    alert = open_low_stock_alert(db, medicine)
    left = balance(db, medicine.id)
    if alert is None or left is None:
        return
    days = days_left(max(left, Decimal(0)), daily_use(medicine))
    if days is None or days > get_settings().low_stock_days:
        alert.status = AlertStatus.acknowledged
        alert.acknowledged_at = now
        alert.acknowledged_by = user.id if user else None
        alert.resolution = "refilled"


def record_refill(db: Session, medicine: Medicine, units: Decimal, user: User,
                  now: datetime, entry_id: uuid.UUID | None = None) -> StockEntry:
    entry = add_entry(db, medicine, units, StockReason.refill, now, user=user, entry_id=entry_id)
    close_low_stock_if_refilled(db, medicine, user, now)
    db.commit()
    return entry


def record_count(db: Session, medicine: Medicine, counted: Decimal, user: User,
                 now: datetime) -> StockEntry:
    """Someone counted what's left: one entry that brings the total to `counted`."""
    # Hold the medicine until the commit. New stock entries for it, such as another count or
    # a dose, wait for that, so the total can't change between reading and correcting it.
    db.scalar(select(Medicine.id).where(Medicine.id == medicine.id).with_for_update())
    current = balance(db, medicine.id) or Decimal(0)
    entry = add_entry(db, medicine, counted - current, StockReason.count, now, user=user)
    close_low_stock_if_refilled(db, medicine, user, now)
    check_low_stock(db, medicine, now)
    db.commit()
    return entry


@dataclass
class StockSummary:
    medicine_id: object
    name: str
    strength: str | None
    tracked: bool
    units_left: float | None
    units_used: float | None  # since the last refill or count
    units_per_dose: float
    units_per_dose_assumed: bool
    daily_use: float | None
    days_left: int | None
    runs_out_on: date | None
    last_refill_at: datetime | None


def summary(db: Session, medicine: Medicine, today: date) -> StockSummary:
    entries = db.scalars(select(StockEntry).where(StockEntry.medicine_id == medicine.id)
                         .order_by(StockEntry.created_at)).all()
    per_day = daily_use(medicine)
    base = StockSummary(medicine_id=medicine.id, name=medicine.name, strength=medicine.strength,
                        tracked=bool(entries), units_left=None, units_used=None,
                        units_per_dose=float(units_per_dose(medicine)),
                        units_per_dose_assumed=not medicine.units_per_dose,
                        daily_use=float(per_day) if per_day is not None else None,
                        days_left=None, runs_out_on=None, last_refill_at=None)
    if not entries:
        return base
    left = max(sum((e.change for e in entries), Decimal(0)), Decimal(0))
    resets = [i for i, e in enumerate(entries) if e.reason != StockReason.dose_taken]
    after_reset = entries[resets[-1] + 1:] if resets else entries
    used = -sum((e.change for e in after_reset if e.reason == StockReason.dose_taken),
                Decimal(0))
    refills = [e for e in entries if e.reason == StockReason.refill]
    days = days_left(left, per_day)
    base.units_left = float(left)
    base.units_used = float(used)
    base.days_left = days
    base.runs_out_on = today + timedelta(days=days) if days is not None else None
    base.last_refill_at = refills[-1].created_at if refills else None
    return base
