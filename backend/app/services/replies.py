"""What happens when someone answers the bot (S2, S6, S7). Rules only, except
free text, which goes to the intent classifier (keyword safety net first).

The rules are the same wherever the answer comes from. This file also reads
Telegram's updates; services/chatbox.py is the way in from the app's own chat,
and calls `handle_button`, `act_on` and `stop_reminders` below.

  /start <code>          link the chat; a parent then gets the consent question
  button "c:y" / "c:n"   consent granted / refused
  "STOP"                 consent withdrawn, no more reminders
  button "t:<id>"        the doses on that reminder are taken
  button "n:<id>"        not yet: nothing changes, the follow-up still comes
  free text              intent:
      help     -> SOS alert to every family member, right away (not held back)
      taken    -> the doses of the latest open reminder are taken
      not_yet  -> acknowledged, nothing changes
      refill / unknown -> forwarded to the family owner to read

  From a family member's chat (they only get alerts), one kind of tap:
  button "a:<id>" / "f:<id>"  the SOS on that message is seen: on it / false alarm

Every update is recorded once in `inbound_messages` (by Telegram's update_id),
so a repeated delivery is ignored. The text itself is not stored or logged; it
only goes into an alert when a person needs to read it (SOS, unclear reply).
"""

import logging
import uuid
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Alert,
    AlertKind,
    ConsentStatus,
    DoseEvent,
    DoseStatus,
    FamilyMember,
    InboundKind,
    InboundMessage,
    MessageKind,
    OutboundMessage,
    Parent,
)
from app.services import doses as dose_rules
from app.services import intent_parser, linking, sos
from app.services.accounts import can_reach, family_members
from app.services.messaging import MessagingGateway
from app.services.outbox import deliver_now

logger = logging.getLogger(__name__)

STOP_WORDS = {"stop", "बंद", "band"}
YES_WORDS = {"yes", "haan", "han", "ha", "हाँ", "हां", "ji", "जी"}

# Where an answer came from. Stored with the dose (confirmed_via) and the SOS (source).
TELEGRAM, CHATBOX = "telegram", "web_chat"

# A reminder can be answered until this long after its dose time (a 9 pm dose until
# 9 am). A "le li" typed later than that could be about another dose.
ANSWER_WINDOW = timedelta(hours=12)
# Still waiting, or past the missed-dose alert (a late "taken" is late but true).
ANSWERABLE = (DoseStatus.reminded, DoseStatus.unconfirmed)


def record_update(db: Session, update_id: int, kind: InboundKind) -> InboundMessage | None:
    """Store the update once. Returns None if it was already handled."""
    inbound = InboundMessage(id=uuid.uuid4(), provider_update_id=f"tg:{update_id}", kind=kind)
    db.add(inbound)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return None
    return inbound


def handle_update(db: Session, update: dict, gateway: MessagingGateway, now: datetime) -> str:
    """Handle one Telegram update. Returns a short label of what happened (for logs/tests)."""
    if "callback_query" in update:
        query = update["callback_query"]
        gateway.answer_callback(query["id"])
        chat_id = query["message"]["chat"]["id"]
        kind, text, data = InboundKind.button, None, query.get("data", "")
    elif "message" in update and "text" in update["message"]:
        chat_id = update["message"]["chat"]["id"]
        text = update["message"]["text"].strip()
        kind = InboundKind.command if text.startswith("/start") else InboundKind.text
        data = None
    else:
        return "ignored"

    inbound = record_update(db, update["update_id"], kind)
    if inbound is None:
        return "duplicate"

    if kind == InboundKind.command:
        return handle_start(db, gateway, now, chat_id, text, inbound)

    parent = db.scalar(select(Parent).where(Parent.telegram_chat_id == chat_id))
    if parent is None:
        member = db.scalar(select(FamilyMember).where(FamilyMember.telegram_chat_id == chat_id))
        if member is not None and kind == InboundKind.button:
            inbound.member_id = member.id
            db.commit()
            return handle_member_button(db, gateway, now, member, data)
        # Family members only receive alerts; other messages and unknown chats are ignored.
        return "not_a_parent"
    inbound.parent_id = parent.id
    db.commit()

    if kind == InboundKind.button:
        return handle_button(db, gateway, now, parent, data, inbound, channel=TELEGRAM)
    return handle_text(db, gateway, now, parent, text, inbound)


def handle_start(db, gateway, now, chat_id: int, text: str, inbound: InboundMessage) -> str:
    code = text.removeprefix("/start").strip()
    person = linking.find_by_code(db, code) if code else None
    if person is None:
        # Not recorded in the outbox: there's no known person to attach it to.
        gateway.send_template(str(chat_id), "link_invalid", "en", {})
        return "link_invalid"

    linking.link_chat(db, person, chat_id)
    if isinstance(person, FamilyMember):
        inbound.member_id = person.id
        db.commit()
        deliver_now(db, gateway, now, kind=MessageKind.ack, template="member_linked",
                    member=person)
        return "member_linked"

    inbound.parent_id = person.id
    if person.consent_status == ConsentStatus.refused:
        person.consent_status = ConsentStatus.pending  # a new link means asking again
    db.commit()
    if person.consent_status == ConsentStatus.granted:
        deliver_now(db, gateway, now, kind=MessageKind.ack, template="ack_consent_yes",
                    parent=person)
        return "parent_relinked"
    deliver_now(db, gateway, now, kind=MessageKind.consent, template="consent_request",
                parent=person)
    return "consent_asked"


def set_consent(db, gateway, now, parent: Parent, granted: bool) -> str:
    parent.consent_status = ConsentStatus.granted if granted else ConsentStatus.refused
    db.commit()
    if can_reach(parent):  # the app's Yes button also works for a parent without Telegram
        deliver_now(db, gateway, now, kind=MessageKind.ack,
                    template="ack_consent_yes" if granted else "ack_consent_no", parent=parent)
    return "consent_granted" if granted else "consent_refused"


def handle_button(db, gateway, now, parent: Parent, data: str, inbound: InboundMessage,
                  channel: str) -> str:
    action, _, ref = data.partition(":")
    inbound.intent_source = "button"
    if action == "c":
        inbound.intent = "consent_yes" if ref == "y" else "consent_no"
        db.commit()
        return set_consent(db, gateway, now, parent, granted=(ref == "y"))
    if parent.consent_status != ConsentStatus.granted:
        db.commit()
        return "no_consent"
    if action == "t":
        doses = doses_for_message(db, parent, ref)
        if not doses:  # not one of this parent's reminders: don't say "noted"
            db.commit()
            return "unknown_button"
        inbound.intent = "taken"
        return mark_taken(db, gateway, now, parent, doses, channel)
    if action == "n":
        inbound.intent = "not_yet"
        db.commit()
        deliver_now(db, gateway, now, kind=MessageKind.ack, template="ack_not_yet",
                    parent=parent)
        return "not_yet"
    db.commit()
    return "unknown_button"


def doses_for_message(db, parent: Parent, ref: str) -> list[DoseEvent]:
    try:
        message_id = uuid.UUID(ref)
    except ValueError:
        return []
    return db.scalars(select(DoseEvent).where(
        DoseEvent.parent_id == parent.id,
        (DoseEvent.reminder_message_id == message_id)
        | (DoseEvent.follow_up_message_id == message_id))).all()


def can_answer(dose: DoseEvent, now: datetime) -> bool:
    return dose.status in ANSWERABLE and dose.scheduled_at > now - ANSWER_WINDOW


def open_doses(db, parent: Parent, now: datetime) -> list[DoseEvent]:
    """The doses of the latest reminder that can still be answered."""
    doses = db.scalars(select(DoseEvent)
                       .where(DoseEvent.parent_id == parent.id,
                              DoseEvent.status.in_(ANSWERABLE),
                              DoseEvent.scheduled_at > now - ANSWER_WINDOW)
                       .order_by(DoseEvent.scheduled_at.desc())).all()
    return [d for d in doses if d.scheduled_at == doses[0].scheduled_at]


def mark_taken(db, gateway, now, parent: Parent, doses: list[DoseEvent], channel: str) -> str:
    # "Taken" also counts after the missed-dose alert (late but true); a dose
    # already answered is left alone. The rules live in services/doses.py.
    changed = dose_rules.mark_taken(db, doses, now, via=channel)
    deliver_now(db, gateway, now, kind=MessageKind.ack, template="ack_taken", parent=parent)
    return f"taken:{len(changed)}"


def is_stop(text: str) -> bool:
    return text.lower().strip(" .!?") in STOP_WORDS


def stop_reminders(db, gateway, now, parent: Parent, inbound: InboundMessage) -> str:
    inbound.intent, inbound.intent_source = "stop", "rule"
    parent.consent_status = ConsentStatus.refused
    db.commit()
    deliver_now(db, gateway, now, kind=MessageKind.ack, template="ack_stop", parent=parent)
    return "stopped"


def handle_text(db, gateway, now, parent: Parent, text: str, inbound: InboundMessage) -> str:
    if is_stop(text):
        return stop_reminders(db, gateway, now, parent, inbound)

    if parent.consent_status != ConsentStatus.granted:
        # Typing "haan" instead of tapping the button counts as yes.
        if text.lower().strip(" .!?") in YES_WORDS:
            inbound.intent, inbound.intent_source = "consent_yes", "rule"
            db.commit()
            return set_consent(db, gateway, now, parent, granted=True)
        db.commit()
        deliver_now(db, gateway, now, kind=MessageKind.consent, template="consent_request",
                    parent=parent)
        return "consent_asked"

    result = intent_parser.classify(text, related_id=inbound.id)
    inbound.intent, inbound.intent_source = result.intent, result.source
    db.commit()
    return act_on(db, gateway, now, parent, text, result.intent, channel=TELEGRAM)


def act_on(db, gateway, now, parent: Parent, text: str, intent: str, channel: str) -> str:
    """What each understood reply does. Fixed rules: the AI only said what the text means."""
    if intent == "help":
        sos.raise_sos(db, gateway, now, parent, text, source=channel)
        return "sos"
    if intent == "taken":
        return mark_taken(db, gateway, now, parent, open_doses(db, parent, now), channel)
    if intent == "not_yet":
        deliver_now(db, gateway, now, kind=MessageKind.ack, template="ack_not_yet",
                    parent=parent)
        return "not_yet"
    return forward_to_owner(db, gateway, now, parent, text, intent)


def handle_member_button(db, gateway, now, member: FamilyMember, data: str) -> str:
    """A family member tapped "I've seen it" (a:) or "False alarm" (f:) on an SOS."""
    action, _, ref = data.partition(":")
    if action not in ("a", "f"):
        return "unknown_button"
    try:
        message = db.get(OutboundMessage, uuid.UUID(ref))
    except ValueError:
        message = None
    alert = db.get(Alert, message.alert_id) if message and message.alert_id else None
    if alert is None or alert.family_id != member.family_id:
        return "unknown_button"
    resolution = "on_it" if action == "a" else "false_alarm"
    if not sos.acknowledge(db, gateway, now, alert, member=member, user=None,
                           resolution=resolution):
        return "already_acknowledged"
    deliver_now(db, gateway, now, kind=MessageKind.ack, template="sos_ack_confirm",
                member=member, alert=alert)
    return f"sos_{resolution}"


def forward_to_owner(db, gateway, now, parent: Parent, text: str, intent: str) -> str:
    alert = Alert(family_id=parent.family_id, parent_id=parent.id,
                  kind=AlertKind.unknown_reply, details={"text": text, "intent": intent})
    db.add(alert)
    db.commit()
    for owner in family_members(db, parent.family_id, owners_only=True):
        deliver_now(db, gateway, now, kind=MessageKind.alert, template="unknown_reply_alert",
                    params={"parent_name": parent.name, "text": text}, member=owner,
                    alert=alert)
    deliver_now(db, gateway, now, kind=MessageKind.ack, template="ack_unknown", parent=parent)
    return "forwarded"
