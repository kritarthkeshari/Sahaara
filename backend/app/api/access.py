"""Access checks shared by the routes: is this user allowed to see this parent?

A parent (or prescription) outside the user's families returns 404, not 403,
so the API never confirms that someone else's record exists.
"""

import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import FamilyMember, MemberRole, Parent, Prescription, User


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


def require_parent(db: Session, user: User, parent_id: uuid.UUID, owner: bool = False
                   ) -> Parent:
    parent = db.get(Parent, parent_id)
    if parent is None or membership(db, user, parent.family_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Parent not found")
    require_family(db, user, parent.family_id, owner=owner)
    return parent


def require_prescription(db: Session, user: User, prescription_id: uuid.UUID,
                         owner: bool = False) -> tuple[Prescription, Parent]:
    prescription = db.get(Prescription, prescription_id)
    if prescription is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Prescription not found")
    try:
        parent = require_parent(db, user, prescription.parent_id, owner=owner)
    except HTTPException as exc:
        if exc.status_code == status.HTTP_404_NOT_FOUND:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Prescription not found") from exc
        raise
    return prescription, parent
