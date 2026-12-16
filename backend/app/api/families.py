"""Families and parents (SCOPE S1, S2)."""

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.access import require_family
from app.auth import get_current_user
from app.db import get_db
from app.models import Family, FamilyMember, MemberRole, Parent, User
from app.schemas import FamilyCreate, FamilyOut, ParentCreate, ParentOut

router = APIRouter(prefix="/api/v1", tags=["families"])


def family_out(family: Family, role: str) -> FamilyOut:
    return FamilyOut(id=family.id, name=family.name, role=role,
                     parents=[ParentOut.model_validate(p) for p in family.parents])


@router.post("/families", status_code=status.HTTP_201_CREATED)
def create_family(body: FamilyCreate, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)) -> FamilyOut:
    """Create a care circle; the creator becomes its owner."""
    family = Family(name=body.name)
    db.add(family)
    db.add(FamilyMember(family=family, user_id=user.id, role=MemberRole.owner,
                        name=body.owner_name, phone=user.phone))
    db.commit()
    return family_out(family, MemberRole.owner)


@router.get("/families")
def list_families(user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)) -> list[FamilyOut]:
    rows = db.execute(
        select(Family, FamilyMember.role)
        .join(FamilyMember, FamilyMember.family_id == Family.id)
        .where(FamilyMember.user_id == user.id)
        .order_by(Family.created_at)
    ).all()
    return [family_out(family, role) for family, role in rows]


@router.post("/families/{family_id}/parents", status_code=status.HTTP_201_CREATED)
def add_parent(family_id: uuid.UUID, body: ParentCreate,
               user: User = Depends(get_current_user),
               db: Session = Depends(get_db)) -> ParentOut:
    require_family(db, user, family_id, owner=True)
    parent = Parent(family_id=family_id, **body.model_dump())
    db.add(parent)
    db.commit()
    return ParentOut.model_validate(parent)
