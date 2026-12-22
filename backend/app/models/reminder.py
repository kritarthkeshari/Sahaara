"""Dose events, outgoing messages and alerts: what the worker creates.

The life of one dose (S5, S7):

  scheduled ─(dose time)─> reminded ─(60 min, no reply)─> follow-up sent
                              │                                  │
                              │                        (30 min, no reply)
                              ▼                                  ▼
                       taken / not_taken  (from replies,   unconfirmed + missed-dose alert
                                           next slice)

  skipped: the reminder was due more than an hour ago when the worker got to it
  (for example the worker was down). Sending a very late reminder could cause a
  double dose, so it's not sent; it's logged and shown on the dashboard instead.

`outbound_messages` is an outbox: every message is written as `queued` first,
then the worker sends it. A failed send is retried on the next ticks, up to
MAX_SEND_ATTEMPTS, then marked `failed` (that count feeds the ops page).
"""

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class DoseStatus(enum.StrEnum):
    scheduled = "scheduled"
    reminded = "reminded"
    taken = "taken"
    not_taken = "not_taken"
    unconfirmed = "unconfirmed"
    skipped = "skipped"


class MessageKind(enum.StrEnum):
    reminder = "reminder"
    follow_up = "follow_up"
    alert = "alert"
    consent = "consent"
    ack = "ack"


class MessageStatus(enum.StrEnum):
    queued = "queued"
    sent = "sent"
    delivered = "delivered"
    failed = "failed"


class AlertKind(enum.StrEnum):
    missed_dose = "missed_dose"
    sos = "sos"
    unknown_reply = "unknown_reply"
    low_stock = "low_stock"


class InboundKind(enum.StrEnum):
    button = "button"
    text = "text"
    command = "command"


class AlertStatus(enum.StrEnum):
    open = "open"
    acknowledged = "acknowledged"


class OutboundMessage(Base):
    __tablename__ = "outbound_messages"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # Exactly one recipient: the parent (reminders) or a family member (alerts).
    parent_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("parents.id"), nullable=True,
                                                        index=True)
    member_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("family_members.id"),
                                                        nullable=True, index=True)
    kind: Mapped[MessageKind] = mapped_column(Enum(MessageKind, name="message_kind"))
    template: Mapped[str] = mapped_column(String(60))  # a key of message_texts.TEXTS
    # Values filled into the template (e.g. medicine names). Kept so a retry
    # sends the same text. Never logged.
    params: Mapped[dict] = mapped_column(JSONB, default=dict)
    status: Mapped[MessageStatus] = mapped_column(
        Enum(MessageStatus, name="message_status"), default=MessageStatus.queued, index=True
    )
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    # The alert this message is about (SOS, missed dose, low stock), so the
    # dashboard can show who it reached and the "I've seen it" button finds it.
    alert_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("alerts.id"), nullable=True,
                                                       index=True)
    # Telegram's "chat:message" id, or a made-up one for a message in the app's chat.
    provider_message_id: Mapped[str | None] = mapped_column(String(128), nullable=True,
                                                            unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DoseEvent(Base):
    """One medicine, due at one time, for one parent."""

    __tablename__ = "dose_events"
    # The worker may run the same minute twice: this makes creating events safe to repeat.
    __table_args__ = (UniqueConstraint("schedule_id", "scheduled_at",
                                       name="uq_dose_events_schedule_time"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    parent_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("parents.id"), index=True)
    medicine_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("medicines.id"), index=True)
    schedule_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("medicine_schedules.id"))
    slot: Mapped[str] = mapped_column(String(10))
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)  # UTC
    status: Mapped[DoseStatus] = mapped_column(
        Enum(DoseStatus, name="dose_status"), default=DoseStatus.scheduled, index=True
    )
    reminder_message_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("outbound_messages.id"), nullable=True, index=True
    )
    follow_up_message_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("outbound_messages.id"), nullable=True, index=True
    )
    reminded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    followed_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True),
                                                            nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Who said it was taken, and how: web_chat or telegram (the parent answered the
    # reminder), web_parent ("I took it"), web_caregiver ("I gave it") or web_earner.
    confirmed_via: Mapped[str | None] = mapped_column(String(20), nullable=True)
    confirmed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    medicine = relationship("Medicine")


class Alert(Base):
    """Something the family should look at. Decided by rules only, never by the AI."""

    __tablename__ = "alerts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    family_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("families.id"), index=True)
    parent_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("parents.id"), index=True)
    kind: Mapped[AlertKind] = mapped_column(Enum(AlertKind, name="alert_kind"))
    status: Mapped[AlertStatus] = mapped_column(
        Enum(AlertStatus, name="alert_status"), default=AlertStatus.open, index=True
    )
    # What happened, for the dashboard, e.g. {"medicines": [...], "scheduled_at": "..."}.
    details: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    acknowledged_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"),
                                                              nullable=True)
    # The family member who acknowledged (from the web or Telegram's "I've seen
    # it" button; a member may have no web login).
    acknowledged_member_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("family_members.id"), nullable=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True),
                                                             nullable=True)
    # SOS only: "on_it" or "false_alarm", chosen when acknowledging.
    resolution: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # SOS only: how many times the alert was re-sent (on Telegram), and when last.
    notify_count: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    last_notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True),
                                                              nullable=True)


class InboundMessage(Base):
    """One answer to the bot: a button tap or a text in the app's chat, or a Telegram update.

    The text itself is **not** stored here (it's personal and health data); only
    what we understood from it. `provider_update_id` is unique, so an update
    delivered twice is handled once.
    """

    __tablename__ = "inbound_messages"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    provider_update_id: Mapped[str] = mapped_column(String(64), unique=True)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("parents.id"), nullable=True,
                                                        index=True)
    member_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("family_members.id"),
                                                        nullable=True)
    kind: Mapped[InboundKind] = mapped_column(Enum(InboundKind, name="inbound_kind"))
    intent: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # Where the intent came from: button, safety_net, llm, llm_low_confidence, llm_failed, rule
    intent_source: Mapped[str | None] = mapped_column(String(30), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
