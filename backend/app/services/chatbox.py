"""The app's chatbox (S19): where the bot's messages show and get answered.

It is a second way in to the same bot, not a second set of rules:

  what the bot said   rows of `outbound_messages`, worded by message_texts
  buttons             the same button data as on Telegram, handled by replies.py
  typed messages      the same steps as on Telegram: STOP, emergency words, then the
                      intent classifier. The one difference: a message that isn't a
                      reply is a question, so the chat assistant answers it (S13).

What a person types is never stored. A reply is kept as what it was understood
to mean (`inbound_messages.intent`); the browser shows their own words only
until the page is reloaded.

A message counts as "opened" once the person's chat (or SOS alarm) has loaded
it. The chatbox can't push to a phone, so this is how the family can tell a
message that reached an open page from one that is still waiting.
"""

import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.models import (
    Alert,
    DoseEvent,
    DoseStatus,
    FamilyMember,
    InboundKind,
    InboundMessage,
    MessageStatus,
    OutboundMessage,
    Parent,
)
from app.services import intent_parser, replies
from app.services.accounts import family_members
from app.services.intent_parser import IntentResult
from app.services.intent_rules import contains_emergency, is_question
from app.services.message_texts import Button, render_stored
from app.services.messaging import MessagingGateway
from app.services.outbox import NEEDS_CONSENT

MAX_LINES = 50  # how far back the chat goes

# The messages that announce an alert, so the chat can offer "I've seen it" and show who
# did. Later notices about the same alert ("... has seen the SOS") are plain messages.
ALERT_TEMPLATES = {"sos_alert", "sos_repeat", "missed_dose_alert", "low_stock_alert",
                   "unknown_reply_alert"}


@dataclass
class AlertInfo:
    id: uuid.UUID
    kind: str
    status: str  # open or acknowledged
    resolution: str | None  # SOS only: on_it or false_alarm
    seen_by: str | None
    seen_at: datetime | None


@dataclass
class Line:
    """One line of the chat."""

    id: uuid.UUID
    sender: str  # "bot" or "me"
    at: datetime
    kind: str  # bot: reminder, follow_up, alert, consent, ack. me: button or text
    text: str | None = None  # bot only; "me" has no text because it's never stored
    intent: str | None = None  # me: what it was understood to mean
    buttons: list[Button] = field(default_factory=list)  # reminders, while an answer counts
    taken: bool = False  # reminders: every dose on it is marked taken, by anyone
    alert: AlertInfo | None = None


# --- Reading the chat ---------------------------------------------------------------------

def belongs_to(person: Parent | FamilyMember):
    if isinstance(person, Parent):
        return OutboundMessage.parent_id == person.id
    return OutboundMessage.member_id == person.id


def lines_for(db: Session, person: Parent | FamilyMember, now: datetime) -> list[Line]:
    """The conversation with this person, oldest first."""
    # Queued messages aren't out yet. A failed reminder stays hidden, because the reason
    # can be that the parent withdrew consent; anything else that failed on Telegram can
    # still be read here.
    visible = or_(OutboundMessage.status.in_([MessageStatus.sent, MessageStatus.delivered]),
                  (OutboundMessage.status == MessageStatus.failed)
                  & OutboundMessage.kind.not_in(NEEDS_CONSENT))
    sent = db.scalars(select(OutboundMessage).where(belongs_to(person), visible)
                      .order_by(OutboundMessage.created_at.desc()).limit(MAX_LINES)).all()
    answered: list[InboundMessage] = []
    if isinstance(person, Parent):
        answered = db.scalars(select(InboundMessage)
                              .where(InboundMessage.parent_id == person.id,
                                     InboundMessage.intent.is_not(None))
                              .order_by(InboundMessage.created_at.desc())
                              .limit(MAX_LINES)).all()

    # Sorted by when each row was stored, so a reply always comes after what it answers.
    rows = [(m.created_at, line) for m, line in zip(sent, bot_lines(db, person, sent, now),
                                                    strict=True)]
    rows += [(m.created_at, Line(id=m.id, sender="me", at=m.created_at, kind=m.kind.value,
                                 intent=m.intent)) for m in answered]
    rows.sort(key=lambda row: row[0])
    return [line for _, line in rows][-MAX_LINES:]


def bot_lines(db: Session, person: Parent | FamilyMember, messages: list[OutboundMessage],
              now: datetime) -> list[Line]:
    language = person.language if isinstance(person, Parent) else "en"
    doses = doses_by_message(db, [m.id for m in messages if m.kind in NEEDS_CONSENT])
    alerts = alerts_by_id(db, person, [m.alert_id for m in messages if m.alert_id])
    lines = []
    for m in messages:
        text, buttons = render_stored(m.template, language, m.params, ref=str(m.id))
        asked = doses[m.id]
        lines.append(Line(
            id=m.id, sender="bot", at=m.sent_at or m.created_at, kind=m.kind.value, text=text,
            # Members answer alerts with "I've seen it" (AlertInfo), so only a reminder that
            # can still be answered gets the bot's own buttons.
            buttons=buttons if any(replies.can_answer(d, now) for d in asked) else [],
            taken=bool(asked) and all(d.status == DoseStatus.taken for d in asked),
            alert=alerts.get(m.alert_id) if m.template in ALERT_TEMPLATES else None))
    return lines


def doses_by_message(db: Session, ids: list[uuid.UUID]) -> dict[uuid.UUID, list[DoseEvent]]:
    """The doses each reminder asks about. Once there's a follow-up, they belong to that, so
    the same doses never have two sets of buttons."""
    result: dict[uuid.UUID, list[DoseEvent]] = defaultdict(list)
    for dose in db.scalars(select(DoseEvent).where(or_(
            DoseEvent.reminder_message_id.in_(ids), DoseEvent.follow_up_message_id.in_(ids)))):
        result[dose.follow_up_message_id or dose.reminder_message_id].append(dose)
    return result


def alerts_by_id(db: Session, person: Parent | FamilyMember, ids: list[uuid.UUID]
                 ) -> dict[uuid.UUID, AlertInfo]:
    names = {m.id: m.name for m in family_members(db, person.family_id)}
    return {a.id: AlertInfo(id=a.id, kind=a.kind.value, status=a.status.value,
                            resolution=a.resolution, seen_by=names.get(a.acknowledged_member_id),
                            seen_at=a.acknowledged_at)
            for a in db.scalars(select(Alert).where(Alert.id.in_(ids)))}


def mark_opened(db: Session, *conditions) -> None:
    """Sent messages that match are now opened: their person's page has loaded them."""
    db.execute(update(OutboundMessage)
               .where(OutboundMessage.status == MessageStatus.sent, *conditions)
               .values(status=MessageStatus.delivered))
    db.commit()


def unopened(db: Session, person: Parent | FamilyMember) -> int:
    """How many messages wait for this person (the number on the Chat tab)."""
    return db.scalar(select(func.count()).select_from(OutboundMessage)
                     .where(belongs_to(person), OutboundMessage.status == MessageStatus.sent))


# --- Answering in the chat ----------------------------------------------------------------

def record(db: Session, parent: Parent, kind: InboundKind, intent: str | None = None,
           source: str | None = None) -> InboundMessage:
    """Keep one answer from the chat: what it meant, never the words."""
    inbound_id = uuid.uuid4()
    inbound = InboundMessage(id=inbound_id, provider_update_id=f"chat:{inbound_id}",
                             parent_id=parent.id, kind=kind, intent=intent, intent_source=source)
    db.add(inbound)
    db.commit()
    return inbound


def tap(db: Session, gateway: MessagingGateway, now: datetime, parent: Parent, data: str) -> str:
    """A button under a reminder: "t:<message id>" taken, "n:<message id>" not yet."""
    inbound = record(db, parent, InboundKind.button)
    return replies.handle_button(db, gateway, now, parent, data, inbound,
                                 channel=replies.CHATBOX)


def needs_ai(text: str) -> bool:
    """STOP and emergency words are handled by rules alone, so they always work."""
    return not (replies.is_stop(text) or contains_emergency(text))


def read_typed(db: Session, gateway: MessagingGateway, now: datetime, parent: Parent, text: str,
               turn_id: uuid.UUID) -> tuple[InboundMessage | None, int]:
    """Handle a parent's typed message with the bot's rules, if it's a reply to the bot.

    Returns (the stored reply, model calls used). None instead of a reply means it's a
    question, for the chat assistant. `turn_id` links the model call to its chat_turns row.
    """
    if replies.is_stop(text):
        inbound = record(db, parent, InboundKind.text)
        replies.stop_reminders(db, gateway, now, parent, inbound)
        return inbound, 0

    result = intent_parser.classify(text, related_id=turn_id)  # emergency words first, no AI
    calls = 1 if result.call else 0
    waiting = bool(replies.open_doses(db, parent, now))
    if not is_reply(result, text, waiting):
        return None, calls
    inbound = record(db, parent, InboundKind.text, result.intent, result.source)
    replies.act_on(db, gateway, now, parent, text, result.intent, channel=replies.CHATBOX)
    return inbound, calls


def is_reply(result: IntentResult, text: str, waiting: bool) -> bool:
    """Is this message for the bot's rules (True) or a question for the assistant (False)?

    `waiting`: a reminder can still be answered. When in doubt nothing is marked taken:
    an unsure reading that comes back True is forwarded to the earner, not acted on.
    """
    if result.source == "llm_failed":
        return True  # nobody could read it, so a person in the family should
    # What the model said, before the confidence check turned an unsure one into "unknown".
    guess = result.llm_intent or result.intent
    if guess == "help":
        return True  # sure: an SOS. Unsure: forwarded to the earner
    if guess == "unknown" or is_question(text):
        return False
    return guess == "refill" or waiting  # "taken" and "not yet" need a reminder to answer
