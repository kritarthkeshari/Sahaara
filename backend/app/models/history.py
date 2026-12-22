"""The parent's medical history (S15): what the family knows, typed by the family.

- `history_entries`: one row per thing to know: a condition (diagnosis), an
  allergy, an operation or hospital stay, or a medicine taken before the family
  used this app.
- `health_profiles`: one row per parent with the short facts someone needs in a
  hurry: blood group, birth year, the regular doctor, and care notes.

No AI writes here. Dates are kept as people remember them: "2015", "2015-03"
or "2015-03-10" (see app/services/medical_history.py), so nobody has to invent a day.
"""

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class HistoryKind(enum.StrEnum):
    condition = "condition"  # diagnosed with
    allergy = "allergy"
    surgery = "surgery"  # an operation or a hospital stay
    past_medicine = "past_medicine"  # taken before, not tracked in the app


class HistoryEntry(Base):
    __tablename__ = "history_entries"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    parent_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("parents.id"), index=True)
    kind: Mapped[HistoryKind] = mapped_column(Enum(HistoryKind, name="history_kind"))
    title: Mapped[str] = mapped_column(String(120))
    since: Mapped[str | None] = mapped_column(String(10), nullable=True)  # None: not known
    until: Mapped[str | None] = mapped_column(String(10), nullable=True)  # None: still true
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class HealthProfile(Base):
    __tablename__ = "health_profiles"

    parent_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("parents.id"), primary_key=True)
    blood_group: Mapped[str | None] = mapped_column(String(3), nullable=True)
    birth_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    doctor_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    doctor_phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    hospital: Mapped[str | None] = mapped_column(String(150), nullable=True)
    care_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(),
                                                 onupdate=func.now())
