"""The SOS alarm (S7, S12). Rules only: the AI never raises, cancels or acknowledges one.

  raise_sos    an SOS alert, sent at once to every family member (owner first):
               to the app's chatbox, or to Telegram when that's on. The
               parent gets a fixed reply (never AI-written) that says to call
               112 if it gets worse. Nothing is held back for approval:
               delaying an SOS is the bigger risk.
  repeat_open  worker step, Telegram only: an SOS nobody has acknowledged is re-sent
               every `sos_repeat_minutes`, at most `sos_max_repeats` times. In the
               app the alarm on the page rings by itself until someone answers.
  acknowledge  a person (dashboard, chat or Telegram button) says they've seen it,
               "on_it" or "false_alarm". The first one counts; everyone else
               and the parent are told who it was.

The parent's own words go only into the alert and the family's messages,
never into logs.
"""

import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import (
    Alert,
    AlertKind,
    AlertStatus,
    FamilyMember,
    MessageKind,
    OutboundMessage,
    Parent,
    User,
)
from app.services.accounts import family_members
from app.services.message_texts import RESOLUTION_TEXT
from app.services.messaging import MessagingGateway
from app.services.outbox import deliver_now

logger = logging.getLogger(__name__)

RESOLUTIONS = set(RESOLUTION_TEXT)  # on_it, false_alarm
HELP_BUTTON_TEXT = "Pressed the help button in the app"


def sos_params(parent: Parent, alert: Alert) -> dict:
    local = alert.created_at.astimezone(ZoneInfo(parent.timezone)).strftime("%H:%M")
    return {"parent_name": parent.name, "text": alert.details.get("text", ""),
            "phone": parent.phone, "time": local}


def raise_sos(db: Session, gateway: MessagingGateway, now: datetime, parent: Parent,
              text: str, source: str) -> Alert:
    """Create the alert and tell everyone now. `source`: telegram, web_button or web_chat."""
    alert = Alert(family_id=parent.family_id, parent_id=parent.id, kind=AlertKind.sos,
                  details={"text": text, "source": source}, created_at=now,
                  last_notified_at=now)
    db.add(alert)
    db.commit()
    params = sos_params(parent, alert)
    # Every member, connected or not: a failed send shows on the alarm screen
    # as "not delivered to X", which the family needs to know.
    for member in family_members(db, parent.family_id):
        deliver_now(db, gateway, now, kind=MessageKind.alert, template="sos_alert",
                    params=params, member=member, alert=alert)
    deliver_now(db, gateway, now, kind=MessageKind.ack, template="ack_help", parent=parent)
    logger.warning("SOS raised for parent %s (%s)", parent.id, source)
    return alert


def repeat_open(db: Session, now: datetime) -> int:
    """Queue a repeat for each open SOS that's due one. The outbox step sends them."""
    settings = get_settings()
    if not settings.telegram_on:
        return 0  # the page keeps ringing; 15 copies in the chat would only bury it
    cutoff = now - timedelta(minutes=settings.sos_repeat_minutes)
    due = db.scalars(select(Alert).where(Alert.kind == AlertKind.sos,
                                         Alert.status == AlertStatus.open,
                                         Alert.notify_count < settings.sos_max_repeats,
                                         Alert.last_notified_at <= cutoff)).all()
    for alert in due:
        parent = db.get(Parent, alert.parent_id)
        params = sos_params(parent, alert)
        for member in family_members(db, alert.family_id, reachable_only=True):
            db.add(OutboundMessage(member_id=member.id, kind=MessageKind.alert,
                                   template="sos_repeat", params=params, alert_id=alert.id))
        alert.notify_count += 1
        alert.last_notified_at = now
        if alert.notify_count == settings.sos_max_repeats:
            logger.warning("SOS %s still not acknowledged after %d repeats; repeats stop",
                           alert.id, alert.notify_count)
    db.commit()
    return len(due)


def acknowledge(db: Session, gateway: MessagingGateway, now: datetime, alert: Alert,
                member: FamilyMember | None, user: User | None,
                resolution: str | None = None) -> bool:
    """Mark the alert as seen. Returns False if someone already had (the first one counts)."""
    if alert.status != AlertStatus.open:
        return False
    alert.status = AlertStatus.acknowledged
    alert.acknowledged_at = now
    alert.acknowledged_member_id = member.id if member else None
    alert.acknowledged_by = user.id if user else (member.user_id if member else None)
    if alert.kind == AlertKind.sos:
        alert.resolution = resolution if resolution in RESOLUTIONS else "on_it"
    db.commit()

    if alert.kind == AlertKind.sos:
        parent = db.get(Parent, alert.parent_id)
        who = member.name if member else "Someone in the family"
        notice = {"who": who, "parent_name": parent.name,
                  "resolution": RESOLUTION_TEXT[alert.resolution]}
        for other in family_members(db, alert.family_id, reachable_only=True):
            if member is None or other.id != member.id:
                deliver_now(db, gateway, now, kind=MessageKind.alert,
                            template="sos_acknowledged", params=notice, member=other,
                            alert=alert)
        deliver_now(db, gateway, now, kind=MessageKind.ack, template="ack_sos_seen",
                    params={"who": who}, parent=parent)
    return True
