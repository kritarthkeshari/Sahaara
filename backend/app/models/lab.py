"""Lab reports and the values approved from them (SCOPE S14).

The order of events (the same approval guardrail as prescriptions):
  1. A photo of a lab report is uploaded        -> lab_reports.status = uploaded
  2. Claude reads it                            -> extracted_json, status = needs_review
  3. The earner checks and edits it, approves   -> approved_json, approved_by/at
  4. Only now are `lab_results` rows created, and only they reach a chart.

Another document (kind = other: a discharge summary, a scan report, a PDF) is
stored and listed, but never read: its status is `stored`.

`test_key` is checked in code against app/services/lab_tests.py, not by a
database enum, so tracking one more test needs no migration.
"""

import enum
import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class LabReportKind(enum.StrEnum):
    lab_report = "lab_report"  # read by the AI, then checked by the earner
    other = "other"  # stored and listed, never read


class LabReportStatus(enum.StrEnum):
    uploaded = "uploaded"
    extracting = "extracting"
    needs_review = "needs_review"
    approved = "approved"
    rejected = "rejected"
    failed = "failed"  # the reading failed: the earner can still type the values in
    stored = "stored"  # another document: kept and listed, never read


class LabReport(Base):
    __tablename__ = "lab_reports"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    parent_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("parents.id"), index=True)
    uploaded_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[LabReportKind] = mapped_column(Enum(LabReportKind, name="lab_report_kind"))
    file_name: Mapped[str] = mapped_column(String(120))  # shown in the list
    file_key: Mapped[str] = mapped_column(String(200))  # storage key, never a public URL
    mime_type: Mapped[str] = mapped_column(String(50))
    status: Mapped[LabReportStatus] = mapped_column(
        Enum(LabReportStatus, name="lab_report_status"), default=LabReportStatus.uploaded,
        index=True,
    )
    # What the model read, and what the earner approved: the difference between
    # the two is the earner's corrections.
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


class LabResult(Base):
    """One approved value. Only the earner's approval creates these rows."""

    __tablename__ = "lab_results"
    # The same test on the same sample date can't be counted twice (for example
    # when a report is uploaded again). This index also serves lookups by parent.
    __table_args__ = (UniqueConstraint("parent_id", "test_key", "collected_on",
                                       name="uq_lab_results_test_per_day"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    parent_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("parents.id"))
    report_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lab_reports.id"), index=True)
    test_key: Mapped[str] = mapped_column(String(30))  # a key in app/services/lab_tests.py
    value: Mapped[Decimal] = mapped_column(Numeric(10, 3))  # as printed, never converted
    unit: Mapped[str] = mapped_column(String(20))  # as printed
    # The lab's own normal range, either end optional. Only labels the value.
    ref_low: Mapped[Decimal | None] = mapped_column(Numeric(10, 3), nullable=True)
    ref_high: Mapped[Decimal | None] = mapped_column(Numeric(10, 3), nullable=True)
    collected_on: Mapped[date] = mapped_column(Date)  # the sample collection date
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
