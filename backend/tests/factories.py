"""Builds synthetic test data straight in the (rolled-back) test session.

All names and numbers are made up (+9198000000xx is not a real range we use).
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models import (
    ConsentStatus,
    Family,
    FamilyMember,
    Frequency,
    Medicine,
    MedicineSchedule,
    MedicineSource,
    MemberRole,
    Parent,
    User,
)

OWNER_PHONE = "+919800000001"
PARENT_PHONE = "+919800000002"
HELPER_PHONE = "+919800000003"
# Made-up Telegram chat ids (who has linked the bot).
OWNER_CHAT, PARENT_CHAT, HELPER_CHAT = 1001, 1002, 1003
KOLKATA = ZoneInfo("Asia/Kolkata")


@dataclass
class World:
    user: User
    family: Family
    owner: FamilyMember
    helper: FamilyMember
    parent: Parent


def make_world(db: Session, consent: ConsentStatus = ConsentStatus.granted,
               linked: bool = True) -> World:
    """A family with an owner, a helper and a parent. `linked`: all have Telegram."""
    user = User(auth_uid=f"dev:{OWNER_PHONE}", phone=OWNER_PHONE)
    family = Family(name="Test family")
    owner = FamilyMember(family=family, role=MemberRole.owner, name="Earner",
                         phone=OWNER_PHONE, telegram_chat_id=OWNER_CHAT if linked else None)
    helper = FamilyMember(family=family, role=MemberRole.helper, name="Helper",
                          phone=HELPER_PHONE, telegram_chat_id=HELPER_CHAT if linked else None)
    parent = Parent(family=family, name="Test parent", phone=PARENT_PHONE, language="hi",
                    consent_status=consent, telegram_chat_id=PARENT_CHAT if linked else None)
    db.add_all([user, family, owner, helper, parent])
    db.flush()
    owner.user_id = user.id
    db.commit()
    return World(user, family, owner, helper, parent)


def add_medicine(db: Session, parent: Parent, name: str, slots: dict[str, time],
                 start: date, end: date | None = None, days: list[str] | None = None,
                 frequency: Frequency = Frequency.daily, strength: str = "5 mg") -> Medicine:
    medicine = Medicine(parent_id=parent.id, name=name, strength=strength, frequency=frequency,
                        start_date=start, end_date=end, source=MedicineSource.manual)
    db.add(medicine)
    for slot, at in slots.items():
        db.add(MedicineSchedule(medicine=medicine, slot=slot, time_of_day=at,
                                days_of_week=days or []))
    db.commit()
    return medicine


def local(day: date, hour: int, minute: int = 0) -> datetime:
    """A Kolkata wall-clock time, as the UTC datetime the worker would see."""
    return datetime.combine(day, time(hour, minute), tzinfo=KOLKATA).astimezone(UTC)
