"""The reminder rules (S5, S7). Plain rules, no AI: the worker runs `run_tick` every minute.

Each step takes `now` as an argument instead of reading the clock, so tests can
replay a whole day in a few lines.

  1. create_dose_events   today's doses for every parent who gave consent
  2. queue_reminders      doses that are due -> one reminder per parent per time
  3. queue_follow_ups     reminded, no reply for 60 min -> one follow-up
  4. mark_unconfirmed     follow-up unanswered for 30 min -> unconfirmed,
                          missed-dose alert to the family owner
  5. sos.repeat_open      an SOS nobody acknowledged is re-sent (S12)
  6. outbox.send_queued   send queued messages through the gateway

Every step is safe to run twice: a dose event is unique per (schedule, time),
and each step only picks up rows in the state it expects. It holds those rows
until it has saved them (`with_for_update`), so a dose the parent confirms at the
same moment can't be overwritten as missed. A row someone else holds right now is
left for the next minute (`skip_locked`).
"""

import logging
import uuid
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.models import (
    Alert,
    AlertKind,
    ConsentStatus,
    DoseEvent,
    DoseStatus,
    FamilyMember,
    Frequency,
    Medicine,
    MedicineSchedule,
    MemberRole,
    MessageKind,
    OutboundMessage,
    Parent,
)
from app.services import outbox, sos
from app.services.messaging import MessagingGateway
from app.services.prescription_check import overlaps

logger = logging.getLogger(__name__)

# A reminder more than this late isn't sent (it could cause a double dose).
LATE_LIMIT = timedelta(minutes=60)
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def is_due_on(medicine: Medicine, schedule: MedicineSchedule, day: date) -> bool:
    if day < medicine.start_date:
        return False
    if medicine.end_date is not None and day > medicine.end_date:
        return False
    return not schedule.days_of_week or WEEKDAYS[day.weekday()] in schedule.days_of_week


def label(medicine: Medicine) -> str:
    return f"{medicine.name} {medicine.strength or ''}".strip()


def labels(events: list[DoseEvent]) -> list[str]:
    """Medicine names for a message, sorted so the text is always the same."""
    return sorted(label(e.medicine) for e in events)


def replaced_dose_asked(db: Session, medicine: Medicine, slot: str, at: datetime) -> bool:
    """Was this dose already asked today for the medicine this one replaced?

    A new prescription approved at 8:20 can replace a medicine whose 8:00 dose was
    already asked, or taken. Asking again for the new one could mean a double dose.
    """
    asked = db.scalars(
        select(Medicine.name).join(DoseEvent, DoseEvent.medicine_id == Medicine.id)
        .where(Medicine.parent_id == medicine.parent_id, Medicine.id != medicine.id,
               Medicine.active.is_(False), DoseEvent.slot == slot,
               DoseEvent.scheduled_at.between(at - timedelta(hours=12), at + timedelta(hours=12)),
               DoseEvent.status != DoseStatus.scheduled))
    return any(overlaps(name, medicine.name) for name in asked)


def create_dose_events(db: Session, now: datetime) -> int:
    """Create today's dose events (in each parent's own time zone)."""
    rows = db.execute(
        select(MedicineSchedule, Medicine, Parent)
        .join(Medicine, MedicineSchedule.medicine_id == Medicine.id)
        .join(Parent, Medicine.parent_id == Parent.id)
        .where(Medicine.active.is_(True),
               Medicine.frequency != Frequency.as_needed,
               # No consent, no reminders, so no dose events either: otherwise
               # doses nobody was reminded about would raise missed-dose alerts.
               Parent.consent_status == ConsentStatus.granted)
    ).all()

    values = []
    for schedule, medicine, parent in rows:
        zone = ZoneInfo(parent.timezone)
        today = now.astimezone(zone).date()
        if not is_due_on(medicine, schedule, today):
            continue
        at = datetime.combine(today, schedule.time_of_day, tzinfo=zone).astimezone(UTC)
        if at < now - LATE_LIMIT:
            continue  # e.g. a morning medicine approved in the afternoon: starts tomorrow
        if replaced_dose_asked(db, medicine, schedule.slot, at):
            continue
        values.append({"id": uuid.uuid4(), "parent_id": parent.id, "medicine_id": medicine.id,
                       "schedule_id": schedule.id, "slot": schedule.slot, "scheduled_at": at,
                       "status": DoseStatus.scheduled})
    if not values:
        return 0
    # Rows that already exist are skipped; RETURNING lists only the new ones.
    new_ids = db.scalars(insert(DoseEvent).values(values)
                         .on_conflict_do_nothing(constraint="uq_dose_events_schedule_time")
                         .returning(DoseEvent.id)).all()
    db.commit()
    return len(new_ids)


def queue_reminders(db: Session, now: datetime) -> int:
    """Doses whose time has come: one reminder message per parent per dose time."""
    due = db.execute(
        select(DoseEvent, Parent.consent_status)
        .join(Parent, DoseEvent.parent_id == Parent.id)
        .where(DoseEvent.status == DoseStatus.scheduled, DoseEvent.scheduled_at <= now)
        .options(joinedload(DoseEvent.medicine))
        .order_by(DoseEvent.scheduled_at)
        .with_for_update(of=DoseEvent, skip_locked=True)
    ).all()

    groups: dict[tuple, list[DoseEvent]] = defaultdict(list)
    skipped = 0
    for event, consent in due:
        if event.scheduled_at < now - LATE_LIMIT or consent != ConsentStatus.granted:
            event.status = DoseStatus.skipped
            event.resolved_at = now
            skipped += 1
        else:
            groups[(event.parent_id, event.scheduled_at)].append(event)
    if skipped:
        logger.warning("skipped %d dose reminders (too late, or consent withdrawn)", skipped)

    for (parent_id, _at), events in groups.items():
        message = OutboundMessage(
            parent_id=parent_id, kind=MessageKind.reminder, template="dose_reminder",
            params={"slot": events[0].slot, "medicines": labels(events)},
        )
        db.add(message)
        db.flush()  # gives the message its id
        for event in events:
            event.status = DoseStatus.reminded
            event.reminder_message_id = message.id
            event.reminded_at = now
    db.commit()
    return len(groups)


def queue_follow_ups(db: Session, now: datetime) -> int:
    """Reminded, and still no reply after `follow_up_minutes`: send one follow-up."""
    cutoff = now - timedelta(minutes=get_settings().follow_up_minutes)
    waiting = db.scalars(
        select(DoseEvent)
        .where(DoseEvent.status == DoseStatus.reminded,
               DoseEvent.follow_up_message_id.is_(None),
               DoseEvent.reminded_at <= cutoff)
        .options(joinedload(DoseEvent.medicine))
        .order_by(DoseEvent.scheduled_at)
        .with_for_update(of=DoseEvent, skip_locked=True)
    ).all()

    groups: dict[uuid.UUID, list[DoseEvent]] = defaultdict(list)
    for event in waiting:
        groups[event.reminder_message_id].append(event)

    for events in groups.values():
        message = OutboundMessage(
            parent_id=events[0].parent_id, kind=MessageKind.follow_up,
            template="dose_follow_up",
            params={"slot": events[0].slot, "medicines": labels(events)},
        )
        db.add(message)
        db.flush()
        for event in events:
            event.follow_up_message_id = message.id
            event.followed_up_at = now
    db.commit()
    return len(groups)


def mark_unconfirmed(db: Session, now: datetime) -> int:
    """Follow-up unanswered too: the dose is unconfirmed and the family owner is alerted."""
    cutoff = now - timedelta(minutes=get_settings().unconfirmed_after_minutes)
    expired = db.scalars(
        select(DoseEvent)
        .where(DoseEvent.status == DoseStatus.reminded, DoseEvent.followed_up_at <= cutoff)
        .options(joinedload(DoseEvent.medicine))
        .order_by(DoseEvent.scheduled_at)
        .with_for_update(of=DoseEvent, skip_locked=True)
    ).all()

    groups: dict[tuple, list[DoseEvent]] = defaultdict(list)
    for event in expired:
        groups[(event.parent_id, event.scheduled_at)].append(event)

    for (parent_id, at), events in groups.items():
        for event in events:
            event.status = DoseStatus.unconfirmed
            event.resolved_at = now
        parent = db.get(Parent, parent_id)
        medicines = labels(events)
        local_time = at.astimezone(ZoneInfo(parent.timezone)).strftime("%H:%M")
        alert = Alert(family_id=parent.family_id, parent_id=parent.id,
                      kind=AlertKind.missed_dose,
                      details={"medicines": medicines, "slot": events[0].slot,
                               "scheduled_at": at.isoformat(), "local_time": local_time})
        db.add(alert)
        db.flush()  # gives the alert its id, for the messages below
        # Missed-dose alerts go to the earner (the family owner); an SOS goes
        # to caregivers too (services/sos.py).
        owners = db.scalars(select(FamilyMember).where(FamilyMember.family_id == parent.family_id,
                                                       FamilyMember.role == MemberRole.owner))
        for owner in owners:
            db.add(OutboundMessage(member_id=owner.id, kind=MessageKind.alert,
                                   template="missed_dose_alert", alert_id=alert.id,
                                   params={"parent_name": parent.name, "time": local_time,
                                           "medicines": medicines}))
    db.commit()
    return len(groups)


def run_tick(db: Session, gateway: MessagingGateway, now: datetime) -> dict:
    """All steps in order. A failing step is logged and the others still run."""
    results: dict = {}
    steps = [
        ("created", lambda: create_dose_events(db, now)),
        ("reminders", lambda: queue_reminders(db, now)),
        ("follow_ups", lambda: queue_follow_ups(db, now)),
        ("unconfirmed", lambda: mark_unconfirmed(db, now)),
        ("sos_repeats", lambda: sos.repeat_open(db, now)),
        ("sends", lambda: outbox.send_queued(db, gateway, now)),
    ]
    for name, step in steps:
        try:
            results[name] = step()
        except Exception:  # noqa: BLE001 - keep the worker alive; the error is logged
            db.rollback()
            logger.exception("reminder step %s failed", name)
            results[name] = "error"
    return results
