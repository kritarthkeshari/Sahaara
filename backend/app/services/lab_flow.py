"""The lab report flow (SCOPE S14), with the same approval guardrail as prescriptions.

  a lab report:      upload -> run_extraction (Claude reads it) -> earner reviews -> approve
                                                                                \\-> reject
  another document:  upload -> stored (listed, never read)

Only `approve()` creates lab_results rows, and only a family owner can call it
(checked in the API). Only approved values reach a chart. The values only get
a label against the lab's own range: no alert, no advice.
"""

import logging
import uuid
from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import LabReport, LabReportKind, LabReportStatus, LabResult, Parent, User
from app.schemas import ApprovedLabResult
from app.services import lab_extraction, photo_reading
from app.services.lab_tests import TESTS, review_flags
from app.services.prescription_flow import today_for
from app.services.storage import get_store

logger = logging.getLogger(__name__)

# Module-level name so tests can swap in a fake reader (no API calls in tests).
extract_lab_report = lab_extraction.extract

PHOTO_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
# Another document is only stored, so it can also be a PDF.
DOCUMENT_TYPES = {**PHOTO_TYPES, "application/pdf": ".pdf"}


class FlowError(Exception):
    """A request that breaks the flow's rules (shown to the user as a 409)."""


def allowed_types(kind: LabReportKind) -> dict[str, str]:
    return PHOTO_TYPES if kind == LabReportKind.lab_report else DOCUMENT_TYPES


def display_name(file_name: str | None) -> str:
    """The name shown in the list: no folder path, at most 120 characters."""
    name = (file_name or "").replace("\\", "/").rsplit("/", 1)[-1].strip()
    return (name or "upload")[:120]


def save_upload(db: Session, parent: Parent, user: User, data: bytes, mime_type: str,
                kind: LabReportKind, file_name: str | None,
                report_id: uuid.UUID | None = None) -> LabReport:
    report = LabReport(id=report_id or uuid.uuid4(), parent_id=parent.id, uploaded_by=user.id,
                       kind=kind, file_name=display_name(file_name), mime_type=mime_type,
                       file_key="",
                       status=LabReportStatus.uploaded if kind == LabReportKind.lab_report
                       else LabReportStatus.stored)
    report.file_key = f"lab-reports/{report.id}{DOCUMENT_TYPES[mime_type]}"
    get_store().save(report.file_key, data)
    db.add(report)
    db.commit()
    return report


def run_extraction(report_id: uuid.UUID) -> None:
    """Read the lab report with Claude. Runs after the upload response is sent, or in the
    worker if that reading was cut off.

    Uses its own database session (the request's session is closed by then).
    Any failure marks the report `failed`: the earner can still type the values
    in. It never raises.
    """
    from app.db import SessionLocal  # looked up at call time, so tests can swap it

    started_at = datetime.now(UTC)
    with SessionLocal() as db:
        report = photo_reading.claim(db, LabReport, report_id, started_at)
        if report is None:
            return  # someone else is reading it, or there's nothing to read
        try:
            data = get_store().read(report.file_key)
            parsed, _call = extract_lab_report(data, report.mime_type, related_id=report.id)
        except Exception as exc:  # noqa: BLE001 - never crash the background task
            logger.warning("extraction crashed for lab report %s: %s", report.id,
                           type(exc).__name__)
            parsed = None

        if not photo_reading.still_mine(db, report, started_at):
            return  # rejected while it was being read: leave it rejected
        if parsed is None:
            report.status = LabReportStatus.failed
        else:
            report.extracted_json = parsed.model_dump(mode="json")
            report.prompt_version = lab_extraction.PROMPT_VERSION
            report.status = LabReportStatus.needs_review
        db.commit()


def with_review_flags(extracted: dict | None) -> dict | None:
    """Add `needs_review` to each value read, for the review screen (lab_tests.review_flags)."""
    if extracted is None:
        return None
    results = extracted.get("results", [])
    flagged = [{**r, "needs_review": flag} for r, flag in zip(results, review_flags(results),
                                                             strict=True)]
    return {**extracted, "results": flagged}


def approve(db: Session, report: LabReport, parent: Parent, user: User, collected_on: date,
            results: list[ApprovedLabResult]) -> list[LabResult]:
    """The earner's approval: only now are the values saved, and charted."""
    decision = {"collected_on": collected_on.isoformat(),
                "results": [r.model_dump(mode="json") for r in results]}
    # Two approvals at the same moment wait for each other here.
    db.refresh(report, with_for_update=True)
    if (report.status, report.approved_by, report.approved_json) == (
            LabReportStatus.approved, user.id, decision):
        # The same person approving the same values again: the first answer got lost on the way.
        return list(db.scalars(select(LabResult).where(LabResult.report_id == report.id)))
    if report.status not in (LabReportStatus.needs_review, LabReportStatus.failed):
        raise FlowError(f"lab report is {report.status}, not waiting for review")
    if collected_on > today_for(parent):
        raise FlowError("The sample date is after today")

    keys = [r.test for r in results]
    recorded = db.scalars(select(LabResult.test_key).where(
        LabResult.parent_id == parent.id, LabResult.collected_on == collected_on,
        LabResult.test_key.in_(keys))).all()
    if recorded:
        names = ", ".join(TESTS[key].name for key in keys if key in recorded)
        raise FlowError(f"Already recorded for {collected_on:%d %b %Y}: {names}")

    created = [LabResult(parent_id=parent.id, report_id=report.id, test_key=r.test,
                         value=r.value, unit=r.unit, ref_low=r.ref_low, ref_high=r.ref_high,
                         collected_on=collected_on) for r in results]
    db.add_all(created)
    report.approved_json = decision
    report.approved_by = user.id
    report.approved_at = datetime.now(UTC)
    report.status = LabReportStatus.approved
    try:
        db.commit()
    except IntegrityError as exc:  # the same values approved at the same moment elsewhere
        db.rollback()
        raise FlowError("Some of these values were just recorded. Reload and check.") from exc
    return created


def reject(db: Session, report: LabReport) -> None:
    """Also allowed while it is being read (for example a wrong photo)."""
    db.refresh(report, with_for_update=True)  # not while someone is approving it
    if report.status in (LabReportStatus.approved, LabReportStatus.stored):
        raise FlowError(f"lab report is {report.status}, not waiting for review")
    report.status = LabReportStatus.rejected
    db.commit()
