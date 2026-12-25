"""The daily limits: typed messages and photos per login, and what the AI may cost in all.

They're about money. Every one of these can lead to a paid call to Claude, and the login of
the public demo is there for everyone. The day starts at midnight, India time.

An emergency never depends on them: the help button, STOP and the emergency words work
without the AI (chatbox.needs_ai).
"""

from datetime import datetime, time
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import ChatTurn, LabReport, LlmCall, Prescription, User

ZONE = ZoneInfo("Asia/Kolkata")


def day_start(now: datetime) -> datetime:
    return datetime.combine(now.astimezone(ZONE).date(), time(0, 0), tzinfo=ZONE)


def messages_today(db: Session, user: User, now: datetime) -> int:
    """Typed messages from this login, replies included."""
    return db.scalar(select(func.count(ChatTurn.id)).where(
        ChatTurn.user_id == user.id, ChatTurn.created_at >= day_start(now)))


def uploads_today(db: Session, user: User, now: datetime) -> int:
    """Photos and documents from this login, for all its parents."""
    return sum(db.scalar(select(func.count(model.id)).where(
        model.uploaded_by == user.id, model.created_at >= day_start(now)))
        for model in (Prescription, LabReport))


def ai_cost_today(db: Session, now: datetime) -> Decimal:
    """What every call to Claude since midnight has cost, in USD."""
    return db.scalar(select(func.coalesce(func.sum(LlmCall.cost_usd), 0)).where(
        LlmCall.created_at >= day_start(now)))
