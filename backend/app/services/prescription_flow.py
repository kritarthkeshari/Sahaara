"""The prescription-to-schedule flow (SCOPE S3), with its approval guardrail.

  upload -> run_extraction (Claude reads it) -> earner reviews (safety check) -> approve
                                                                            \\-> reject

The safety check (S17, prescription_check.py) shows what changed and any recorded
allergy. Approving can stop the medicines the new prescription replaces.

Only `approve()` creates medicines and schedules, and only a family owner can
call it (checked in the API). As-needed (SOS) medicines are saved but get no
schedule, so they're never reminded.
"""

import logging
import uuid
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Frequency,
    Medicine,
    MedicineSchedule,
    MedicineSource,
    Parent,
    Prescription,
    PrescriptionStatus,
    StockReason,
    User,
)
from app.schemas import ApprovedMedicine
from app.services import medical_history, photo_reading, rx_extraction, stock
from app.services import prescription_check as check
from app.services.storage import get_store

logger = logging.getLogger(__name__)

# Module-level name so tests can swap in a fake reader (no API calls in tests).
extract_prescription = rx_extraction.extract

ALLOWED_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}


class FlowError(Exception):
    """A request that breaks the flow's rules (shown to the user as a 409)."""


def save_upload(db: Session, parent: Parent, user: User, data: bytes, mime_type: str,
                prescription_id: uuid.UUID | None = None) -> Prescription:
    prescription = Prescription(id=prescription_id or uuid.uuid4(), parent_id=parent.id,
                                uploaded_by=user.id, mime_type=mime_type, file_key="",
                                status=PrescriptionStatus.uploaded)
    prescription.file_key = f"prescriptions/{prescription.id}{ALLOWED_TYPES[mime_type]}"
    get_store().save(prescription.file_key, data)
    db.add(prescription)
    db.commit()
    return prescription


def run_extraction(prescription_id: uuid.UUID) -> None:
    """Read the prescription with Claude. Runs after the upload response is sent, or in the
    worker if that reading was cut off.

    Uses its own database session (the request's session is closed by then).
    Any failure marks the prescription `failed`: the earner then types the
    medicines in by hand. It never raises.
    """
    from app.db import SessionLocal  # looked up at call time, so tests can swap it

    started_at = datetime.now(UTC)
    with SessionLocal() as db:
        prescription = photo_reading.claim(db, Prescription, prescription_id, started_at)
        if prescription is None:
            return  # someone else is reading it, or there's nothing to read
        try:
            data = get_store().read(prescription.file_key)
            parsed, _call = extract_prescription(data, prescription.mime_type,
                                                 related_id=prescription.id)
        except Exception as exc:  # noqa: BLE001 - never crash the background task
            logger.warning("extraction crashed for prescription %s: %s", prescription.id,
                           type(exc).__name__)
            parsed = None

        if not photo_reading.still_mine(db, prescription, started_at):
            return  # rejected while it was being read: leave it rejected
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
            medicines: list[ApprovedMedicine], start: date | None = None,
            stop_ids: Sequence[uuid.UUID] = (), allergy_confirmed: bool = False
            ) -> list[Medicine]:
    """The earner's approval: create medicines and their reminder schedules.

    `stop_ids` are the current medicines the earner chose to stop. Everything is
    saved in one commit, so the parent never has both the old and the new list.
    """
    decision = {"medicines": [m.model_dump() for m in medicines],
                "stopped_medicine_ids": [str(i) for i in dict.fromkeys(stop_ids)]}
    # Two approvals at the same moment wait for each other here. The second one then finds
    # it approved, so the parent can't get every medicine twice.
    db.refresh(prescription, with_for_update=True)
    if prescription.status == PrescriptionStatus.approved and approved_before(
            prescription, user, decision):
        return list(db.scalars(select(Medicine).order_by(Medicine.created_at)
                               .where(Medicine.prescription_id == prescription.id)))
    if prescription.status not in (PrescriptionStatus.needs_review, PrescriptionStatus.failed):
        raise FlowError(f"prescription is {prescription.status}, not waiting for review")

    # Checked again here, not only on the screen: the list may have been edited since.
    warnings = check.allergy_warnings(check.recorded_allergies(db, parent.id),
                                      [m.name for m in medicines])
    if warnings and not allergy_confirmed:
        raise FlowError(f"Recorded allergy: {warnings[0].reason}. Confirm that you checked "
                        "with the doctor first")

    start = start or today_for(parent)
    current = {m.id: m for m in check.current_medicines(db, parent.id, start)}
    if not set(stop_ids) <= set(current):
        raise FlowError("A medicine to stop isn't one of the current medicines any more. "
                        "Open the review again")
    stopped = [current[uuid.UUID(i)] for i in decision["stopped_medicine_ids"]]
    now = datetime.now(UTC)
    for old in stopped:
        medical_history.end_medicine(db, old, parent, user, now)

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
        replaced = [old for old in stopped if check.same_name(old.name, medicine.name)]
        if len(replaced) == 1:
            carry_over(db, replaced[0], medicine, user, now)

    # What the earner decided, also in the safety check, for the record.
    prescription.approved_json = {
        **decision, "allergy_warnings_confirmed": [w.reason for w in warnings]}
    prescription.approved_by = user.id
    prescription.approved_at = now
    prescription.status = PrescriptionStatus.approved
    db.commit()
    return created


def approved_before(prescription: Prescription, user: User, decision: dict) -> bool:
    """The same person approving the same list again: the first answer got lost on the way."""
    saved = prescription.approved_json or {}
    return prescription.approved_by == user.id and all(
        saved.get(what) == value for what, value in decision.items())


def carry_over(db: Session, old: Medicine, new: Medicine, user: User, now: datetime) -> None:
    """The new prescription continues the same medicine: keep what the family knows about it."""
    new.taking_since = old.taking_since
    new.condition_id = old.condition_id
    # The strips at home are only the same tablets if the strength and form are too.
    same_tablets = all((a or "").replace(" ", "").lower() == (b or "").replace(" ", "").lower()
                       for a, b in ((old.strength, new.strength), (old.form, new.form)))
    left = stock.balance(db, old.id)
    if same_tablets and left is not None and left > 0:
        db.flush()  # gives the new medicine its id
        stock.add_entry(db, new, left, StockReason.count, now, user=user)


def reject(db: Session, prescription: Prescription) -> None:
    db.refresh(prescription, with_for_update=True)  # not while someone is approving it
    if prescription.status == PrescriptionStatus.approved:
        raise FlowError(f"prescription is already {prescription.status}")
    prescription.status = PrescriptionStatus.rejected
    db.commit()
