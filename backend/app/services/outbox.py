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

from app.models import (
    Alert,
    ConsentStatus,
    FamilyMember,
    MessageKind,
    MessageStatus,
    OutboundMessage,
    Parent,
)
from app.services.messaging import GatewayError, MessagingGateway

logger = logging.getLogger(__name__)

MAX_SEND_ATTEMPTS = 3
SEND_BATCH = 100
NEEDS_CONSENT = {MessageKind.reminder, MessageKind.follow_up}


def recipient(db: Session, message: OutboundMessage) -> tuple[str | None, str, str | None]:
    """(chat id, language, reason it can't be sent or None)."""
    if message.parent_id is not None:
        parent = db.get(Parent, message.parent_id)
        if message.kind in NEEDS_CONSENT and parent.consent_status != ConsentStatus.granted:
            return None, parent.language, "parent has not given consent"
        chat = parent.telegram_chat_id
        return (str(chat) if chat else None), parent.language, \
            (None if chat else "parent has not connected Telegram")
    member = db.get(FamilyMember, message.member_id)
    chat = member.telegram_chat_id
    return (str(chat) if chat else None), "en", \
        (None if chat else "family member has not connected Telegram")


def send_one(db: Session, gateway: MessagingGateway, message: OutboundMessage,
             now: datetime) -> str:
    """Try to send one message. Returns "sent", "retry" or "failed". Commits."""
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
        counts[send_one(db, gateway, message, now)] += 1
    return counts


def deliver_now(db: Session, gateway: MessagingGateway, now: datetime, *,
                kind: MessageKind, template: str, params: dict | None = None,
                parent: Parent | None = None, member: FamilyMember | None = None,
                alert: Alert | None = None) -> str:
    """Record a message and send it straight away (acks, consent question, SOS)."""
    message = OutboundMessage(parent_id=parent.id if parent else None,
                              member_id=member.id if member else None,
                              alert_id=alert.id if alert else None,
                              kind=kind, template=template, params=params or {})
    db.add(message)
    db.flush()  # gives it an id (used in button data)
    return send_one(db, gateway, message, now)
