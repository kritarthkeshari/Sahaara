"""The prescription-to-schedule flow (SCOPE S3), with its approval guardrail.

  upload -> run_extraction (Claude reads it) -> earner reviews -> approve
                                                             \\-> reject

Only `approve()` creates medicines and schedules, and only a family owner can
call it (checked in the API). As-needed (SOS) medicines are saved but get no
schedule, so they're never reminded.
"""

import logging
import uuid
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models import (
    Frequency,
    Medicine,
    MedicineSchedule,
    MedicineSource,
    Parent,
    Prescription,
    PrescriptionStatus,
    User,
)
from app.schemas import ApprovedMedicine
from app.services import rx_extraction
from app.services.storage import get_store

logger = logging.getLogger(__name__)

# Module-level name so tests can swap in a fake reader (no API calls in tests).
extract_prescription = rx_extraction.extract

ALLOWED_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}


class FlowError(Exception):
    """A request that breaks the flow's rules (shown to the user as a 409)."""


def save_upload(db: Session, parent: Parent, user: User, data: bytes, mime_type: str
                ) -> Prescription:
    prescription = Prescription(id=uuid.uuid4(), parent_id=parent.id, uploaded_by=user.id,
                                mime_type=mime_type, file_key="",
                                status=PrescriptionStatus.uploaded)
    prescription.file_key = f"prescriptions/{prescription.id}{ALLOWED_TYPES[mime_type]}"
    get_store().save(prescription.file_key, data)
    db.add(prescription)
    db.commit()
    return prescription


def run_extraction(prescription_id: uuid.UUID) -> None:
    """Read the prescription with Claude. Runs after the upload response is sent.

    Uses its own database session (the request's session is closed by then).
    Any failure marks the prescription `failed`: the earner then types the
    medicines in by hand. It never raises.
    """
    from app.db import SessionLocal  # looked up at call time, so tests can swap it

    with SessionLocal() as db:
        prescription = db.get(Prescription, prescription_id)
        if prescription is None:
            return
        prescription.status = PrescriptionStatus.extracting
        db.commit()
        try:
            data = get_store().read(prescription.file_key)
            parsed, _call = extract_prescription(data, prescription.mime_type,
                                                 related_id=prescription.id)
        except Exception as exc:  # noqa: BLE001 - never crash the background task
            logger.warning("extraction crashed for prescription %s: %s", prescription.id,
                           type(exc).__name__)
            parsed = None

        if parsed is None:
            prescription.status = PrescriptionStatus.failed
        else:
            prescription.extracted_json = parsed.model_dump(mode="json")
            prescription.prompt_version = rx_extraction.PROMPT_VERSION
            prescription.status = PrescriptionStatus.needs_review
        db.commit()


def with_review_flags(extracted: dict | None) -> dict | None:
    """Add `needs_review: true` to each low-confidence medicine, for the review screen."""
    if extracted is None:
        return None
    meds = [{**m, "needs_review": m.get("confidence", 0) < rx_extraction.CONFIDENCE_THRESHOLD}
            for m in extracted.get("medicines", [])]
    return {**extracted, "medicines": meds}


def today_for(parent: Parent) -> date:
    return datetime.now(ZoneInfo(parent.timezone)).date()


def approve(db: Session, prescription: Prescription, parent: Parent, user: User,
            medicines: list[ApprovedMedicine], start: date | None = None) -> list[Medicine]:
    """The earner's approval: create medicines and their reminder schedules."""
    if prescription.status not in (PrescriptionStatus.needs_review, PrescriptionStatus.failed):
        raise FlowError(f"prescription is {prescription.status}, not waiting for review")

    start = start or today_for(parent)
    created = []
    for item in medicines:
        medicine = Medicine(
            parent_id=parent.id, name=item.name, strength=item.strength, form=item.form,
            units_per_dose=item.units_per_dose, frequency=Frequency(item.frequency),
            instructions=item.instructions, start_date=start,
            end_date=start + timedelta(days=item.duration_days - 1) if item.duration_days
            else None,
            source=MedicineSource.prescription, prescription_id=prescription.id,
        )
        db.add(medicine)
        # As-needed medicines have no timings, so they get no schedule rows.
        for slot in item.timings:
            db.add(MedicineSchedule(medicine=medicine, slot=slot,
                                    time_of_day=parent.slot_time(slot),
                                    days_of_week=list(item.days_of_week)))
        created.append(medicine)

    prescription.approved_json = {"medicines": [m.model_dump() for m in medicines]}
    prescription.approved_by = user.id
    prescription.approved_at = datetime.now(UTC)
    prescription.status = PrescriptionStatus.approved
    db.commit()
    return created


def reject(db: Session, prescription: Prescription) -> None:
    if prescription.status in (PrescriptionStatus.approved, PrescriptionStatus.rejected):
        raise FlowError(f"prescription is already {prescription.status}")
    prescription.status = PrescriptionStatus.rejected
    db.commit()
