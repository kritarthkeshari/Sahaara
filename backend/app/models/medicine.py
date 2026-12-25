"""Prescriptions, medicines and their schedules.

The order of events (the approval guardrail):
  1. A prescription photo is uploaded           -> prescriptions.status = uploaded
  2. Claude reads it                            -> extracted_json, status = needs_review
  3. The earner checks and edits it, approves   -> approved_json, approved_by/at
  4. Only now are `medicines` and `medicine_schedules` rows created.
Nothing the AI extracted can create a reminder without step 3.

`extracted_json` and `approved_json` are both kept: the difference is the
earner's corrections, which measure how much fixing the AI output needed.

`stock_entries` is a ledger of tablets per medicine: a refill adds, a count
corrects, and each dose marked taken subtracts. What's left is the sum of the
entries (one source of truth, nothing to keep in step). A medicine with no
entries isn't tracked. See app/services/stock.py.
"""

import enum
import uuid
from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class PrescriptionStatus(enum.StrEnum):
    uploaded = "uploaded"
    extracting = "extracting"
    needs_review = "needs_review"
    approved = "approved"
    rejected = "rejected"
    failed = "failed"  # extraction failed: the earner can still type the medicines in


class MedicineSource(enum.StrEnum):
    manual = "manual"
    prescription = "prescription"


class Frequency(enum.StrEnum):
    daily = "daily"
    weekly = "weekly"
    as_needed = "as_needed"  # SOS / PRN: listed, but never reminded


class Prescription(Base):
    __tablename__ = "prescriptions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    parent_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("parents.id"), index=True)
    uploaded_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    file_key: Mapped[str] = mapped_column(String(200))  # storage key, never a public URL
    mime_type: Mapped[str] = mapped_column(String(50))
    status: Mapped[PrescriptionStatus] = mapped_column(
        Enum(PrescriptionStatus, name="prescription_status"), default=PrescriptionStatus.uploaded,
        index=True,
    )
    extracted_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    approved_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # When the last reading began, and how many there were (services/photo_reading.py).
    read_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True),
                                                             nullable=True)
    read_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    approved_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Medicine(Base):
    __tablename__ = "medicines"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    parent_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("parents.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    strength: Mapped[str | None] = mapped_column(String(40), nullable=True)
    form: Mapped[str | None] = mapped_column(String(20), nullable=True)
    units_per_dose: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    frequency: Mapped[Frequency] = mapped_column(Enum(Frequency, name="medicine_frequency"))
    instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)  # None: no end
    source: Mapped[MedicineSource] = mapped_column(Enum(MedicineSource, name="medicine_source"))
    prescription_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("prescriptions.id"), nullable=True, index=True
    )
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Medical history (S15), typed by the earner. `taking_since` is how the family
    # remembers it ("2015" or "2015-03") and can be long before `start_date`, which
    # is when the reminders began. Neither changes a reminder.
    taking_since: Mapped[str | None] = mapped_column(String(10), nullable=True)
    condition_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("history_entries.id", ondelete="SET NULL", name="fk_medicines_condition"),
        nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    schedules: Mapped[list["MedicineSchedule"]] = relationship(
        back_populates="medicine", order_by="MedicineSchedule.time_of_day"
    )


class MedicineSchedule(Base):
    """One reminder time for a medicine. A medicine taken morning and night has two."""

    __tablename__ = "medicine_schedules"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    medicine_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("medicines.id"), index=True)
    slot: Mapped[str] = mapped_column(String(10))  # morning | afternoon | night
    time_of_day: Mapped[time] = mapped_column(Time)  # in the parent's timezone
    # Empty = every day. For weekly medicines, e.g. ["sunday"].
    days_of_week: Mapped[list[str]] = mapped_column(ARRAY(String(10)), default=list)

    medicine: Mapped[Medicine] = relationship(back_populates="schedules")


class StockReason(enum.StrEnum):
    refill = "refill"  # a new strip or bottle: adds
    count = "count"  # someone counted what's left: corrects the total
    dose_taken = "dose_taken"  # a dose marked taken: subtracts its tablets


class StockEntry(Base):
    """One change to a medicine's stock (in tablets, or whatever one dose unit is)."""

    __tablename__ = "stock_entries"
    # A dose subtracts once, however many times it's marked taken.
    __table_args__ = (UniqueConstraint("dose_event_id", name="uq_stock_entries_dose_event"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    medicine_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("medicines.id"), index=True)
    change: Mapped[Decimal] = mapped_column(Numeric(7, 2))  # + adds, - subtracts
    reason: Mapped[StockReason] = mapped_column(Enum(StockReason, name="stock_reason"))
    dose_event_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("dose_events.id"),
                                                            nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
