"""The outbox: every message is written to `outbound_messages`, then sent.

- `send_queued`: the worker sends what's queued, every minute. A temporary
  failure is retried on later ticks, up to MAX_SEND_ATTEMPTS; a permanent one
  (e.g. the parent blocked the bot) fails at once.
- `deliver_now`: replies (acks) and SOS alerts go out immediately, in the same
  request, but are still recorded the same way.

Who may get what (consent guardrail):
- reminders and follow-ups: only to a parent whose consent is `granted`
- the consent question and acks: always (they answer the parent's own action)
- alerts to family members: always (they signed up)
"""

import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import (
    Alert,
    ConsentStatus,
    FamilyMember,
    MessageKind,
    MessageStatus,
    OutboundMessage,
    Parent,
)
from app.services.accounts import can_reach
from app.services.messaging import GatewayError, MessagingGateway

logger = logging.getLogger(__name__)

MAX_SEND_ATTEMPTS = 3
SEND_BATCH = 100
NEEDS_CONSENT = {MessageKind.reminder, MessageKind.follow_up}
CHATBOX = "chatbox"  # the "address" of every message while Telegram is off


def recipient(db: Session, message: OutboundMessage) -> tuple[str | None, str, str | None]:
    """(where it goes, language, reason it can't be sent or None).

    With Telegram that's the person's chat id. The app's chatbox needs no address.
    """
    if message.parent_id is not None:
        person = db.get(Parent, message.parent_id)
        who, language = "parent", person.language
        if message.kind in NEEDS_CONSENT and person.consent_status != ConsentStatus.granted:
            return None, language, "parent has not given consent"
    else:
        person = db.get(FamilyMember, message.member_id)
        who, language = "family member", "en"
    if not can_reach(person):
        return None, language, f"{who} has not connected Telegram"
    if not get_settings().telegram_on:
        return CHATBOX, language, None
    return str(person.telegram_chat_id), language, None


def reach(message: OutboundMessage) -> str:
    """How far a message got, in words the dashboard can show honestly.

    On Telegram, "sent" means it went to the person's phone. The chatbox can't push to a
    phone: the message waits there until they open the app, so "sent" would promise too
    much. There it is "waiting", then "opened" (services/chatbox.py marks it).
    """
    if message.status == MessageStatus.delivered:
        return "opened"
    if message.status == MessageStatus.sent and not get_settings().telegram_on:
        return "waiting"
    return message.status.value  # queued, sent or failed


def why_failed(message: OutboundMessage) -> str | None:
    """The reason a send failed. Old Telegram reasons mean nothing while it's switched off."""
    if message.last_error and "telegram" in message.last_error.lower() \
            and not get_settings().telegram_on:
        return None
    return message.last_error


def send_one(db: Session, gateway: MessagingGateway, message: OutboundMessage,
             now: datetime) -> str | None:
    """Try to send one message. Returns "sent", "retry" or "failed", or None if someone else
    has it. Commits."""
    # The API sends an SOS at once, while the worker may be going through the queue.
    still_waiting = db.scalar(select(OutboundMessage.id)
                              .where(OutboundMessage.id == message.id,
                                     OutboundMessage.status == MessageStatus.queued)
                              .with_for_update(skip_locked=True))
    if still_waiting is None:
        return None

    to, language, reason = recipient(db, message)
    if reason:
        message.status = MessageStatus.failed
        message.last_error = reason
        db.commit()
        return "failed"

    message.attempts += 1
    try:
        message.provider_message_id = gateway.send_template(
            to, message.template, language, message.params, ref=str(message.id))
        message.status = MessageStatus.sent
        message.sent_at = now
        outcome = "sent"
    except Exception as exc:  # noqa: BLE001 - one bad message must not block the rest
        message.last_error = f"{type(exc).__name__}: {exc}"[:500]
        permanent = isinstance(exc, GatewayError) and exc.permanent
        if permanent or message.attempts >= MAX_SEND_ATTEMPTS:
            message.status = MessageStatus.failed
            outcome = "failed"
        else:
            outcome = "retry"
        logger.warning("send failed: message=%s attempt=%d error=%s", message.id,
                       message.attempts, type(exc).__name__)
    # Commit after every message, so a crash half-way never re-sends one already sent.
    db.commit()
    return outcome


def send_queued(db: Session, gateway: MessagingGateway, now: datetime) -> dict[str, int]:
    counts = {"sent": 0, "retry": 0, "failed": 0}
    queued = db.scalars(select(OutboundMessage)
                        .where(OutboundMessage.status == MessageStatus.queued)
                        .order_by(OutboundMessage.created_at).limit(SEND_BATCH)).all()
    for message in queued:
        outcome = send_one(db, gateway, message, now)
        if outcome:
            counts[outcome] += 1
    return counts


def deliver_now(db: Session, gateway: MessagingGateway, now: datetime, *,
                kind: MessageKind, template: str, params: dict | None = None,
                parent: Parent | None = None, member: FamilyMember | None = None,
                alert: Alert | None = None) -> str | None:
    """Record a message and send it straight away (acks, consent question, SOS)."""
    message = OutboundMessage(parent_id=parent.id if parent else None,
                              member_id=member.id if member else None,
                              alert_id=alert.id if alert else None,
                              kind=kind, template=template, params=params or {})
    db.add(message)
    db.flush()  # gives it an id (used in button data)
    return send_one(db, gateway, message, now)
