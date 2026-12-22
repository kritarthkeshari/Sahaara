"""A synthetic demo family for the three logins (local development and the reviewer demo).

Everything here is made up: names, phone numbers (+9198000000xx), medicines and
the dose history. It's for showing the product, never for measuring it: the
README, case study and eval report never quote numbers from this data.

    docker compose exec api python -m app.services.demo_seed

Safe to run again: it only adds what's missing. It never changes an existing
parent's consent (that's the parent's own choice) and never creates messages,
so nothing is sent to anyone.

Logins (pick them on the sign-in screen in development):
  +919800000001  earner (family owner)
  +919800000003  caregiver
  +919800000002  parent
"""

import argparse
import random
import uuid
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, selectinload

from app.models import (
    ConsentStatus,
    DoseEvent,
    DoseStatus,
    Family,
    FamilyMember,
    Frequency,
    HealthProfile,
    HistoryEntry,
    HistoryKind,
    Medicine,
    MedicineSchedule,
    MedicineSource,
    MemberRole,
    Parent,
    StockEntry,
    StockReason,
    User,
)
from app.services import stock

DEMO_FAMILY = "Demo family"
EARNER_PHONE = "+919800000001"
PARENT_PHONE = "+919800000002"
CAREGIVER_PHONE = "+919800000003"
HISTORY_DAYS = 13  # the days before today
# Synthetic medicines, used only when the demo parent has none yet:
# (name, strength, slots, instructions)
MEDICINES = [
    ("Metformin", "500 mg", ["morning", "night"], "After food"),
    ("Amlodipine", "5 mg", ["morning"], None),
    ("Atorvastatin", "10 mg", ["night"], None),
]
# Days of supply at the first refill, by position: the second one runs low,
# so the low-stock view has something to show.
SUPPLY_DAYS = [30, 15, 45]

# Synthetic medical history: (kind, title, since, until, details)
MEDICAL_HISTORY = [
    ("condition", "Type 2 diabetes", "2015", None, "Found in a routine blood test"),
    ("condition", "High blood pressure", "2018-06", None, None),
    ("condition", "High cholesterol", "2020", None, None),
    ("allergy", "Penicillin", None, None, "Rash. Tell every doctor before an antibiotic."),
    ("surgery", "Cataract operation, left eye", "2021-03", "2021-03", None),
    ("past_medicine", "Ramipril 2.5 mg", "2018-06", "2019", "Stopped: dry cough"),
]
# What each synthetic medicine is for, and since when: name -> (condition, taking since)
MEDICINE_BACKGROUND = {
    "Metformin": ("Type 2 diabetes", "2015"),
    "Glimepiride": ("Type 2 diabetes", "2019-04"),
    "Amlodipine": ("High blood pressure", "2019"),
    "Atorvastatin": ("High cholesterol", "2020"),
}


def get_user(db: Session, phone: str) -> User:
    user = db.scalar(select(User).where(User.auth_uid == f"dev:{phone}"))
    if user is None:
        user = User(auth_uid=f"dev:{phone}", phone=phone)
        db.add(user)
        db.flush()
    return user


def get_family(db: Session, earner: User) -> Family:
    family = db.scalar(select(Family).join(FamilyMember, FamilyMember.family_id == Family.id)
                       .where(FamilyMember.user_id == earner.id,
                              FamilyMember.role == MemberRole.owner,
                              Family.name == DEMO_FAMILY))
    if family is None:
        family = Family(name=DEMO_FAMILY)
        db.add(family)
        db.add(FamilyMember(family=family, user_id=earner.id, role=MemberRole.owner,
                            name="Demo earner", phone=EARNER_PHONE))
        db.flush()
    return family


def get_caregiver(db: Session, family: Family) -> FamilyMember:
    member = db.scalar(select(FamilyMember).where(FamilyMember.family_id == family.id,
                                                  FamilyMember.phone == CAREGIVER_PHONE))
    if member is None:
        member = FamilyMember(family_id=family.id, role=MemberRole.caregiver,
                              name="Demo caregiver", phone=CAREGIVER_PHONE)
        db.add(member)
        db.flush()
    return member


def get_parent(db: Session, family: Family) -> Parent:
    parent = db.scalar(select(Parent).where(Parent.family_id == family.id,
                                            Parent.phone == PARENT_PHONE))
    if parent is None:
        # A new synthetic parent with no Telegram: consent is recorded as given
        # so the demo has doses to show. An existing parent's consent is never touched.
        parent = Parent(family_id=family.id, name="Demo parent", phone=PARENT_PHONE,
                        language="hi", consent_status=ConsentStatus.granted)
        db.add(parent)
        db.flush()
    return parent


def active_medicines(db: Session, parent: Parent) -> list[Medicine]:
    return list(db.scalars(select(Medicine).where(Medicine.parent_id == parent.id,
                                                  Medicine.active.is_(True))
                           .options(selectinload(Medicine.schedules))
                           .order_by(Medicine.created_at)))


def add_medicines(db: Session, parent: Parent, start: date) -> None:
    for name, strength, slots, instructions in MEDICINES:
        medicine = Medicine(parent_id=parent.id, name=name, strength=strength, form="tablet",
                            units_per_dose=Decimal(1), frequency=Frequency.daily,
                            instructions=instructions, start_date=start,
                            source=MedicineSource.manual)
        db.add(medicine)
        for slot in slots:
            db.add(MedicineSchedule(medicine=medicine, slot=slot,
                                    time_of_day=parent.slot_time(slot), days_of_week=[]))
    db.flush()


def add_history(db: Session, parent: Parent, medicines: list[Medicine], first: date,
                today: date) -> int:
    """Synthetic past doses: mostly taken, some missed, a few not sent. Returns how many."""
    zone = ZoneInfo(parent.timezone)
    pick = random.Random(2026)  # fixed seed: the same history every time
    rows = []
    day = first
    while day < today:
        for slot in ("morning", "afternoon", "night"):
            roll = pick.random()
            outcome = ("taken" if roll < 0.85 else "unconfirmed" if roll < 0.95 else "skipped")
            via = "web_caregiver" if slot == "morning" and pick.random() < 0.3 else "telegram"
            for medicine in medicines:
                for schedule in medicine.schedules:
                    if schedule.slot != slot or medicine.frequency != Frequency.daily:
                        continue
                    at = datetime.combine(day, schedule.time_of_day, tzinfo=zone).astimezone(UTC)
                    rows.append(history_row(parent, medicine, schedule, at, outcome, via))
        day += timedelta(days=1)
    if not rows:
        return 0
    created = db.scalars(insert(DoseEvent).values(rows)
                         .on_conflict_do_nothing(constraint="uq_dose_events_schedule_time")
                         .returning(DoseEvent.id)).all()
    db.flush()
    return len(created)


def history_row(parent, medicine, schedule, at: datetime, outcome: str, via: str) -> dict:
    row = {"id": uuid.uuid4(), "parent_id": parent.id, "medicine_id": medicine.id,
           "schedule_id": schedule.id, "slot": schedule.slot, "scheduled_at": at,
           "status": DoseStatus(outcome), "reminded_at": None, "followed_up_at": None,
           "resolved_at": at, "confirmed_via": None}
    if outcome == "taken":
        row.update(reminded_at=at, resolved_at=at + timedelta(minutes=12), confirmed_via=via)
    elif outcome == "unconfirmed":
        row.update(reminded_at=at, followed_up_at=at + timedelta(minutes=60),
                   resolved_at=at + timedelta(minutes=90))
    return row


def add_stock(db: Session, medicines: list[Medicine], start: datetime) -> int:
    """A first refill for each untracked medicine, then subtract the taken history doses."""
    added = 0
    for index, medicine in enumerate(medicines):
        per_day = stock.daily_use(medicine)
        if per_day is None or stock.balance(db, medicine.id) is not None:
            continue
        days = SUPPLY_DAYS[index % len(SUPPLY_DAYS)]
        db.add(StockEntry(medicine_id=medicine.id, change=per_day * days,
                          reason=StockReason.refill, created_at=start))
        taken = db.scalars(select(DoseEvent).where(DoseEvent.medicine_id == medicine.id,
                                                   DoseEvent.status == DoseStatus.taken,
                                                   DoseEvent.scheduled_at >= start)).all()
        for dose in taken:
            db.add(StockEntry(medicine_id=medicine.id, change=-stock.units_per_dose(medicine),
                              reason=StockReason.dose_taken, dose_event_id=dose.id,
                              created_at=dose.resolved_at or dose.scheduled_at))
        added += 1
    db.flush()
    return added


def add_medical_history(db: Session, parent: Parent, earner: User,
                        medicines: list[Medicine]) -> int:
    """Synthetic history and key facts, only if the parent has no entries yet."""
    if db.scalar(select(HistoryEntry.id).where(HistoryEntry.parent_id == parent.id).limit(1)):
        return 0
    entries = {title: HistoryEntry(parent_id=parent.id, kind=HistoryKind(kind), title=title,
                                   since=since, until=until, details=details,
                                   created_by=earner.id)
               for kind, title, since, until, details in MEDICAL_HISTORY}
    db.add_all(entries.values())
    if db.get(HealthProfile, parent.id) is None:
        db.add(HealthProfile(parent_id=parent.id, blood_group="B+", birth_year=1955,
                             doctor_name="Dr. Demo (synthetic)", doctor_phone="+919800000009",
                             hospital="Demo City Hospital",
                             care_notes="Hard of hearing in the right ear. Walks with a stick. "
                                        "Keeps old reports in the blue folder.",
                             updated_by=earner.id))
    db.flush()  # gives the entries their ids, for the links below
    for medicine in medicines:
        if medicine.name in MEDICINE_BACKGROUND and medicine.taking_since is None:
            condition, since = MEDICINE_BACKGROUND[medicine.name]
            medicine.condition_id = entries[condition].id
            medicine.taking_since = since
    db.flush()
    return len(entries)


def seed(db: Session, now: datetime | None = None) -> dict:
    now = now or datetime.now(UTC)
    earner = get_user(db, EARNER_PHONE)
    family = get_family(db, earner)
    get_caregiver(db, family)
    parent = get_parent(db, family)
    zone = ZoneInfo(parent.timezone)
    today = now.astimezone(zone).date()
    first = today - timedelta(days=HISTORY_DAYS)

    medicines = active_medicines(db, parent)
    if not medicines:
        add_medicines(db, parent, first)
        medicines = active_medicines(db, parent)
    # The history needs the medicines to have started by then (synthetic data only).
    for medicine in medicines:
        if medicine.start_date > first:
            medicine.start_date = first
    doses = add_history(db, parent, medicines, first, today)
    tracked = add_stock(db, medicines,
                        datetime.combine(first, time(7, 0), tzinfo=zone).astimezone(UTC))
    history = add_medical_history(db, parent, earner, medicines)
    db.commit()
    return {"family": str(family.id), "parent": str(parent.id), "medicines": len(medicines),
            "history_doses_added": doses, "stock_started_for": tracked,
            "medical_history_added": history}


def main() -> None:
    from app.config import get_settings
    from app.db import SessionLocal

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--allow-production", action="store_true",
                        help="also run when APP_ENV=production (the reviewer demo account)")
    args = parser.parse_args()
    if get_settings().app_env == "production" and not args.allow_production:
        raise SystemExit("Refusing to seed a production database without --allow-production")
    with SessionLocal() as db:
        print(seed(db))


if __name__ == "__main__":
    main()
