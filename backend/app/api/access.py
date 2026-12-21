"""Access checks shared by the routes: is this login allowed to see or change this?

Three levels, chosen per route (v2 scope, S10):

  owner=True       the earner only (approve, invite, family settings)
  (default)        family members: the earner and caregivers
  allow_self=True  members, and also the parent themselves (their own doses,
                   medicines, stock and the help button), nothing of anyone else

A parent (or prescription, dose, medicine, lab report) the login can't reach
returns 404, not 403, so the API never confirms that someone else's record exists.
"""

import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    DoseEvent,
    FamilyMember,
    LabReport,
    Medicine,
    MemberRole,
    Parent,
    Prescription,
    User,
)


def membership(db: Session, user: User, family_id: uuid.UUID) -> FamilyMember | None:
    return db.scalar(select(FamilyMember).where(FamilyMember.family_id == family_id,
                                                FamilyMember.user_id == user.id))


def require_family(db: Session, user: User, family_id: uuid.UUID, owner: bool = False
                   ) -> FamilyMember:
    member = membership(db, user, family_id)
    if member is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Family not found")
    if owner and member.role != MemberRole.owner:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the family owner can do this")
    return member


def require_parent(db: Session, user: User, parent_id: uuid.UUID, owner: bool = False,
                   allow_self: bool = False) -> Parent:
    parent = db.get(Parent, parent_id)
    if parent is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Parent not found")
    if allow_self and parent.user_id is not None and parent.user_id == user.id:
        return parent
    if membership(db, user, parent.family_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Parent not found")
    require_family(db, user, parent.family_id, owner=owner)
    return parent


def acting_as(db: Session, user: User, parent: Parent) -> str:
    """How this login relates to the parent: "parent", "earner" or "caregiver".

    Call it after require_parent has allowed the request.
    """
    if parent.user_id is not None and parent.user_id == user.id:
        return "parent"
    member = membership(db, user, parent.family_id)
    return "earner" if member and member.role == MemberRole.owner else "caregiver"


def _renamed_404(exc: HTTPException, what: str) -> HTTPException:
    if exc.status_code == status.HTTP_404_NOT_FOUND:
        return HTTPException(status.HTTP_404_NOT_FOUND, f"{what} not found")
    return exc


def require_prescription(db: Session, user: User, prescription_id: uuid.UUID,
                         owner: bool = False) -> tuple[Prescription, Parent]:
    prescription = db.get(Prescription, prescription_id)
    if prescription is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Prescription not found")
    try:
        parent = require_parent(db, user, prescription.parent_id, owner=owner)
    except HTTPException as exc:
        raise _renamed_404(exc, "Prescription") from exc
    return prescription, parent


def require_dose(db: Session, user: User, dose_id: uuid.UUID, allow_self: bool = False
                 ) -> tuple[DoseEvent, Parent]:
    dose = db.get(DoseEvent, dose_id)
    if dose is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dose not found")
    try:
        parent = require_parent(db, user, dose.parent_id, allow_self=allow_self)
    except HTTPException as exc:
        raise _renamed_404(exc, "Dose") from exc
    return dose, parent


def require_medicine(db: Session, user: User, medicine_id: uuid.UUID) -> tuple[Medicine, Parent]:
    """Members only (earner or caregiver): used for recording refills and counts."""
    medicine = db.get(Medicine, medicine_id)
    if medicine is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Medicine not found")
    try:
        parent = require_parent(db, user, medicine.parent_id)
    except HTTPException as exc:
        raise _renamed_404(exc, "Medicine") from exc
    return medicine, parent


def require_lab_report(db: Session, user: User, report_id: uuid.UUID, owner: bool = False
                       ) -> tuple[LabReport, Parent]:
    """Members only (the parent's own login doesn't see lab reports); owner=True to approve."""
    report = db.get(LabReport, report_id)
    if report is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Lab report not found")
    try:
        parent = require_parent(db, user, report.parent_id, owner=owner)
    except HTTPException as exc:
        raise _renamed_404(exc, "Lab report") from exc
    return report, parent
