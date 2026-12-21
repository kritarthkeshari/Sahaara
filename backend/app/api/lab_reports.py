"""Lab reports (SCOPE S14): upload, review and approval, and the approved values.

Family members (the earner and caregivers) upload and see them; only the
earner approves. The parent's own login doesn't see lab reports.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.access import require_lab_report, require_parent
from app.auth import get_current_user
from app.config import get_settings
from app.db import get_db
from app.models import LabReport, LabReportKind, LabResult, User
from app.schemas import LabApproveRequest, LabReportOut, LabResultOut, LabTestOut
from app.services import lab_flow as flow
from app.services.lab_tests import TEST_KEYS, TESTS, is_chart_unit, range_position
from app.services.storage import get_store

router = APIRouter(prefix="/api/v1", tags=["lab reports"])


def report_out(r: LabReport) -> LabReportOut:
    return LabReportOut(id=r.id, parent_id=r.parent_id, kind=r.kind, file_name=r.file_name,
                        mime_type=r.mime_type, status=r.status, created_at=r.created_at,
                        prompt_version=r.prompt_version,
                        extracted=flow.with_review_flags(r.extracted_json),
                        approved=r.approved_json, approved_at=r.approved_at)


def _number(value) -> float | None:
    return None if value is None else float(value)


def result_out(r: LabResult) -> LabResultOut:
    value, low, high = float(r.value), _number(r.ref_low), _number(r.ref_high)
    return LabResultOut(id=r.id, report_id=r.report_id, test=r.test_key,
                        name=TESTS[r.test_key].name, value=value, unit=r.unit, ref_low=low,
                        ref_high=high, collected_on=r.collected_on,
                        position=range_position(value, low, high),
                        charted=is_chart_unit(r.test_key, r.unit))


@router.post("/parents/{parent_id}/lab-reports", status_code=status.HTTP_202_ACCEPTED)
async def upload_lab_report(parent_id: uuid.UUID, file: UploadFile, background: BackgroundTasks,
                            kind: Annotated[LabReportKind, Form()] = LabReportKind.lab_report,
                            user: User = Depends(get_current_user),
                            db: Session = Depends(get_db)) -> LabReportOut:
    """Save the file. A lab report is then read in the background: poll GET
    /lab-reports/{id}. Another document is only stored."""
    parent = require_parent(db, user, parent_id)
    if file.content_type not in flow.allowed_types(kind):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                            "Upload a JPEG, PNG or WebP photo" if kind == LabReportKind.lab_report
                            else "Upload a photo (JPEG, PNG or WebP) or a PDF")
    limit = get_settings().max_upload_bytes
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "File is over 10 MB")
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The file is empty")

    report = flow.save_upload(db, parent, user, data, file.content_type, kind, file.filename)
    if kind == LabReportKind.lab_report:
        background.add_task(flow.run_extraction, report.id)
    return report_out(report)


@router.get("/parents/{parent_id}/lab-reports")
def list_lab_reports(parent_id: uuid.UUID, user: User = Depends(get_current_user),
                     db: Session = Depends(get_db)) -> list[LabReportOut]:
    require_parent(db, user, parent_id)
    rows = db.scalars(select(LabReport).where(LabReport.parent_id == parent_id)
                      .order_by(LabReport.created_at.desc())).all()
    return [report_out(r) for r in rows]


@router.get("/lab-reports/{report_id}")
def get_lab_report(report_id: uuid.UUID, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)) -> LabReportOut:
    report, _ = require_lab_report(db, user, report_id)
    return report_out(report)


@router.get("/lab-reports/{report_id}/file")
def get_lab_report_file(report_id: uuid.UUID, user: User = Depends(get_current_user),
                        db: Session = Depends(get_db)) -> Response:
    """The file itself, so the review screen can show the photo next to the values."""
    report, _ = require_lab_report(db, user, report_id)
    data = get_store().read(report.file_key)
    return Response(content=data, media_type=report.mime_type,
                    headers={"Cache-Control": "private, no-store"})


@router.post("/lab-reports/{report_id}/approve")
def approve_lab_report(report_id: uuid.UUID, body: LabApproveRequest,
                       user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)) -> list[LabResultOut]:
    """The human approval step: only now are the values saved and charted."""
    report, parent = require_lab_report(db, user, report_id, owner=True)
    try:
        created = flow.approve(db, report, parent, user, body.collected_on, body.results)
    except flow.FlowError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    for result in created:
        db.refresh(result)
    return [result_out(r) for r in created]


@router.post("/lab-reports/{report_id}/reject")
def reject_lab_report(report_id: uuid.UUID, user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)) -> LabReportOut:
    report, _ = require_lab_report(db, user, report_id, owner=True)
    try:
        flow.reject(db, report)
    except flow.FlowError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return report_out(report)


@router.get("/parents/{parent_id}/lab-results")
def list_lab_results(parent_id: uuid.UUID, user: User = Depends(get_current_user),
                     db: Session = Depends(get_db)) -> list[LabResultOut]:
    """The approved values, oldest first, for the trend charts and the table."""
    require_parent(db, user, parent_id)
    rows = db.scalars(select(LabResult).where(LabResult.parent_id == parent_id)).all()
    # Oldest first; tests on the same day in display order (sugar first).
    order = {key: i for i, key in enumerate(TEST_KEYS)}
    rows = sorted(rows, key=lambda r: (r.collected_on, order[r.test_key]))
    return [result_out(r) for r in rows]


@router.get("/lab-tests")
def list_lab_tests(user: User = Depends(get_current_user)) -> list[LabTestOut]:
    """The tracked tests and their chart units, in display order."""
    return [LabTestOut(key=t.key, name=t.name, unit=t.unit) for t in TESTS.values()]
