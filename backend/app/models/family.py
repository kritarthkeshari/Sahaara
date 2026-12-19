"""Who uses the app: the three roles (earner, caregiver, parent) and their family.

- `users`: anyone who logs in. Phone numbers are stored because login is by
  phone (OTP); they're masked in logs.
- `families`: one care circle. Its creator is the owner (the **earner**).
- `family_members`: the owner and any **caregivers**. The owner invites a
  caregiver by phone number; `user_id` stays empty until that phone logs in
  (see app/services/accounts.py).
- `parents`: the people who get the reminders. Each has preferred times for the
  morning, afternoon and night doses, used when a schedule is approved. A
  parent can log in too (same invite-by-phone rule), into a simple view of
  their own medicines: `user_id` links that login.
"""

import enum
import uuid
from datetime import datetime, time

from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, String, Time, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class MemberRole(enum.StrEnum):
    owner = "owner"  # the earner: approves, manages the family, sees everything
    caregiver = "caregiver"  # near the parent: uploads, refills, "I gave it"; never approves


class ConsentStatus(enum.StrEnum):
    pending = "pending"  # consent message not answered yet: nothing else is sent
    granted = "granted"
    refused = "refused"


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # Firebase's user id. In local development it's "dev:<phone>" (see app/auth.py).
    auth_uid: Mapped[str] = mapped_column(String(128), unique=True)
    phone: Mapped[str] = mapped_column(String(20))
    name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Family(Base):
    __tablename__ = "families"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    members: Mapped[list["FamilyMember"]] = relationship(back_populates="family")
    parents: Mapped[list["Parent"]] = relationship(back_populates="family")


class FamilyMember(Base):
    __tablename__ = "family_members"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    family_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("families.id"), index=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), nullable=True,
                                                      index=True)
    role: Mapped[MemberRole] = mapped_column(Enum(MemberRole, name="member_role"))
    name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str] = mapped_column(String(20))
    # Telegram (the messaging channel). `telegram_link_token` is the one-time code
    # in the Start link; it's cleared once the chat is linked, so a leaked link
    # can't be reused. `telegram_chat_id` is where messages are sent.
    telegram_chat_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, unique=True)
    telegram_link_token: Mapped[str | None] = mapped_column(String(40), nullable=True,
                                                            unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    family: Mapped[Family] = relationship(back_populates="members")


class Parent(Base):
    __tablename__ = "parents"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    family_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("families.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str] = mapped_column(String(20))
    language: Mapped[str] = mapped_column(String(5), default="hi")  # "hi" or "en"
    timezone: Mapped[str] = mapped_column(String(40), default="Asia/Kolkata")
    # The parent's own login, once they've logged in with this phone number.
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), nullable=True,
                                                      index=True)
    consent_status: Mapped[ConsentStatus] = mapped_column(
        Enum(ConsentStatus, name="consent_status"), default=ConsentStatus.pending
    )
    # Clock times for each dose slot, in the parent's timezone.
    morning_time: Mapped[time] = mapped_column(Time, default=time(8, 0))
    afternoon_time: Mapped[time] = mapped_column(Time, default=time(14, 0))
    night_time: Mapped[time] = mapped_column(Time, default=time(21, 0))
    # Telegram (the messaging channel). `telegram_link_token` is the one-time code
    # in the Start link; it's cleared once the chat is linked, so a leaked link
    # can't be reused. `telegram_chat_id` is where messages are sent.
    telegram_chat_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, unique=True)
    telegram_link_token: Mapped[str | None] = mapped_column(String(40), nullable=True,
                                                            unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    family: Mapped[Family] = relationship(back_populates="parents")

    def slot_time(self, slot: str) -> time:
        return {"morning": self.morning_time, "afternoon": self.afternoon_time,
                "night": self.night_time}[slot]
