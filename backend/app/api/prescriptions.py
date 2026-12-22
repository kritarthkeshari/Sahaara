"""Prescription upload, review, safety check and approval (SCOPE S3, S17), and the medicine list."""

import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.access import require_parent, require_prescription
from app.auth import get_current_user
from app.config import get_settings
from app.db import get_db
from app.models import Medicine, Prescription, User
from app.schemas import (
    AllergyWarningOut,
    ApproveRequest,
    CheckOut,
    CheckRequest,
    CurrentMedicineOut,
    MedicineOut,
    PrescriptionOut,
)
from app.services import prescription_check
from app.services import prescription_flow as flow
from app.services.storage import get_store

router = APIRouter(prefix="/api/v1", tags=["prescriptions"])


def prescription_out(p: Prescription) -> PrescriptionOut:
    return PrescriptionOut(id=p.id, parent_id=p.parent_id, status=p.status,
                           created_at=p.created_at, prompt_version=p.prompt_version,
                           extracted=flow.with_review_flags(p.extracted_json),
                           approved=p.approved_json, approved_at=p.approved_at)


@router.post("/parents/{parent_id}/prescriptions", status_code=status.HTTP_202_ACCEPTED)
async def upload_prescription(parent_id: uuid.UUID, file: UploadFile,
                              background: BackgroundTasks,
                              user: User = Depends(get_current_user),
                              db: Session = Depends(get_db)) -> PrescriptionOut:
    """Save the photo and start reading it. Poll GET /prescriptions/{id} for the result."""
    parent = require_parent(db, user, parent_id)
    if file.content_type not in flow.ALLOWED_TYPES:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                            "Upload a JPEG, PNG or WebP photo")
    limit = get_settings().max_upload_bytes
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "File is over 10 MB")
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The file is empty")

    prescription = flow.save_upload(db, parent, user, data, file.content_type)
    background.add_task(flow.run_extraction, prescription.id)
    return prescription_out(prescription)


@router.get("/parents/{parent_id}/prescriptions")
def list_prescriptions(parent_id: uuid.UUID, user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)) -> list[PrescriptionOut]:
    require_parent(db, user, parent_id)
    rows = db.scalars(select(Prescription).where(Prescription.parent_id == parent_id)
                      .order_by(Prescription.created_at.desc())).all()
    return [prescription_out(p) for p in rows]


@router.get("/prescriptions/{prescription_id}")
def get_prescription(prescription_id: uuid.UUID, user: User = Depends(get_current_user),
                     db: Session = Depends(get_db)) -> PrescriptionOut:
    prescription, _ = require_prescription(db, user, prescription_id)
    return prescription_out(prescription)


@router.get("/prescriptions/{prescription_id}/file")
def get_prescription_file(prescription_id: uuid.UUID, user: User = Depends(get_current_user),
                          db: Session = Depends(get_db)) -> Response:
    """The photo itself, so the review screen can show it next to the extracted list."""
    prescription, _ = require_prescription(db, user, prescription_id)
    data = get_store().read(prescription.file_key)
    return Response(content=data, media_type=prescription.mime_type,
                    headers={"Cache-Control": "private, no-store"})


@router.post("/prescriptions/{prescription_id}/check")
def check_prescription(prescription_id: uuid.UUID, body: CheckRequest,
                       user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)) -> CheckOut:
    """The safety check for the list as it is on the review screen now. Changes nothing."""
    _, parent = require_prescription(db, user, prescription_id, owner=True)
    allergies = prescription_check.recorded_allergies(db, parent.id)
    warnings = prescription_check.allergy_warnings(allergies, [m.name for m in body.medicines])
    current = prescription_check.compare(
        prescription_check.current_medicines(db, parent.id, flow.today_for(parent)),
        body.medicines)
    return CheckOut(
        allergies=allergies,
        warnings=[AllergyWarningOut(medicine=w.medicine, allergy=w.allergy, reason=w.reason)
                  for w in warnings],
        current=[CurrentMedicineOut(id=c.medicine.id, name=c.medicine.name,
                                    strength=c.medicine.strength, status=c.status,
                                    matched=c.matched, changes=c.changes) for c in current],
    )


@router.post("/prescriptions/{prescription_id}/approve")
def approve_prescription(prescription_id: uuid.UUID, body: ApproveRequest,
                         user: User = Depends(get_current_user),
                         db: Session = Depends(get_db)) -> list[MedicineOut]:
    """The human approval step: only now are medicines and reminder schedules created."""
    prescription, parent = require_prescription(db, user, prescription_id, owner=True)
    try:
        created = flow.approve(db, prescription, parent, user, body.medicines,
                               stop_ids=body.stop_medicine_ids,
                               allergy_confirmed=body.allergy_confirmed)
    except flow.FlowError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    for medicine in created:
        db.refresh(medicine)
    return [MedicineOut.model_validate(m) for m in created]


@router.post("/prescriptions/{prescription_id}/reject")
def reject_prescription(prescription_id: uuid.UUID, user: User = Depends(get_current_user),
                        db: Session = Depends(get_db)) -> PrescriptionOut:
    prescription, _ = require_prescription(db, user, prescription_id, owner=True)
    try:
        flow.reject(db, prescription)
    except flow.FlowError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return prescription_out(prescription)


@router.get("/parents/{parent_id}/medicines")
def list_medicines(parent_id: uuid.UUID, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)) -> list[MedicineOut]:
    """The approved medicines. The parent can see their own."""
    require_parent(db, user, parent_id, allow_self=True)
    rows = db.scalars(select(Medicine).where(Medicine.parent_id == parent_id,
                                             Medicine.active.is_(True))
                      .options(selectinload(Medicine.schedules))
                      .order_by(Medicine.created_at)).all()
    return [MedicineOut.model_validate(m) for m in rows]
