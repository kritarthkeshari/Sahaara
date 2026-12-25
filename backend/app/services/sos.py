"""The SOS alarm (S7, S12). Rules only: the AI never raises, cancels or acknowledges one.

  raise_sos    an SOS alert, sent at once to every family member (owner first):
               to the app's chatbox, or to Telegram when that's on. The
               parent gets a fixed reply (never AI-written) that says to call
               112 if it gets worse. Nothing is held back for approval:
               delaying an SOS is the bigger risk. While the alarm is open, asking
               for help again belongs to it: the family is told again, with the new
               words, and has one alarm to answer. After that it's a new alarm.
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

from sqlalchemy import func, select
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
from app.services.outbox import deliver_now, send_one

logger = logging.getLogger(__name__)

RESOLUTIONS = set(RESOLUTION_TEXT)  # on_it, false_alarm
HELP_BUTTON_TEXT = "Pressed the help button in the app"

# The same words from the same place, this soon: the phone trying again, or a second press
# out of worry. The family has just been told.
SAME_CALL = timedelta(minutes=1)


def calls(alert: Alert) -> list[dict]:
    """Every time the parent asked for help during this alarm, the first one first."""
    first = {"text": alert.details.get("text", ""),
             "source": alert.details.get("source", "telegram"),
             "at": alert.created_at.isoformat()}
    return [first, *alert.details.get("again", [])]


def sos_params(parent: Parent, alert: Alert) -> dict:
    last = calls(alert)[-1]
    local = datetime.fromisoformat(last["at"]).astimezone(ZoneInfo(parent.timezone))
    return {"parent_name": parent.name, "text": last["text"], "phone": parent.phone,
            "time": local.strftime("%H:%M")}


def find_or_open(db: Session, now: datetime, parent: Parent, text: str, source: str
                 ) -> tuple[Alert, bool]:
    """This parent's open alarm with this call in it, and whether there's news to tell."""
    # Two calls at the same moment wait for each other here, so they can't become two alarms.
    # Only this parent's SOS uses this lock, and it ends with the next commit, so nothing
    # else in the app can hold an SOS up.
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(str(parent.id), 0))))
    # If someone is answering the alarm right now, this waits for them and then doesn't find
    # it any more: a call after the answer is a new alarm.
    alert = db.scalar(select(Alert).where(Alert.parent_id == parent.id,
                                          Alert.kind == AlertKind.sos,
                                          Alert.status == AlertStatus.open)
                      .order_by(Alert.created_at.desc()).limit(1)
                      .with_for_update(key_share=True)
                      .execution_options(populate_existing=True))
    if alert is None:
        alert = Alert(family_id=parent.family_id, parent_id=parent.id, kind=AlertKind.sos,
                      details={"text": text, "source": source}, created_at=now,
                      last_notified_at=now)
        db.add(alert)
        db.flush()  # gives it its id
        return alert, True

    last = calls(alert)[-1]
    if (last["text"], last["source"]) == (text, source) \
            and now - datetime.fromisoformat(last["at"]) < SAME_CALL:
        return alert, False
    again = [*alert.details.get("again", []),
             {"text": text, "source": source, "at": now.isoformat()}]
    alert.details = {**alert.details, "again": again}
    alert.last_notified_at, alert.notify_count = now, 0  # the repeats start from the beginning
    return alert, True


def raise_sos(db: Session, gateway: MessagingGateway, now: datetime, parent: Parent,
              text: str, source: str) -> Alert:
    """Open the alarm, or add to it, and tell everyone now. `source`: telegram, web_button or
    web_chat."""
    alert, news = find_or_open(db, now, parent, text, source)
    messages = []
    if news:
        params = sos_params(parent, alert)
        # Every member, connected or not: a failed send shows on the alarm screen
        # as "not delivered to X", which the family needs to know.
        messages = [OutboundMessage(member_id=member.id, alert_id=alert.id, params=params,
                                    kind=MessageKind.alert, template="sos_alert")
                    for member in family_members(db, parent.family_id)]
    # The parent always gets an answer.
    messages.append(OutboundMessage(parent_id=parent.id, params={}, kind=MessageKind.ack,
                                    template="ack_help"))
    db.add_all(messages)
    # The alarm and its messages are saved together. If the program is stopped right after
    # this, the worker finds the messages in the queue and sends them.
    db.commit()
    for message in messages:
        send_one(db, gateway, message, now)
    logger.warning("SOS for parent %s (%s), %d calls in this alarm", parent.id, source,
                   len(calls(alert)))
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
                                         Alert.last_notified_at <= cutoff)
                     # One that is being answered right now needs no repeat.
                     .with_for_update(key_share=True, skip_locked=True)).all()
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
    # Two people can answer at the same moment. ("key_share": sending a message about this
    # alert at the same time is fine.)
    db.refresh(alert, with_for_update={"key_share": True})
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
