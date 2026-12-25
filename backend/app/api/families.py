"""Families, parents and caregivers (SCOPE S1, S2, S10)."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.access import require_family, require_parent
from app.api.idempotency import ActionKey, id_for, once
from app.auth import get_current_user
from app.db import get_db
from app.models import Family, FamilyMember, MemberRole, Parent, User
from app.schemas import (
    CaregiverCreate,
    FamilyCreate,
    FamilyOut,
    MemberOut,
    ParentCreate,
    ParentOut,
)
from app.services import accounts

router = APIRouter(prefix="/api/v1", tags=["families"])


def family_out(family: Family, role: str) -> FamilyOut:
    return FamilyOut(id=family.id, name=family.name, role=role,
                     parents=[ParentOut.model_validate(p) for p in family.parents])


@router.post("/families", status_code=status.HTTP_201_CREATED)
def create_family(body: FamilyCreate, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db), key: ActionKey = None) -> FamilyOut:
    """Create a care circle; the creator becomes its owner."""
    family_id = id_for(user, "family", key)

    def create() -> Family:
        family = Family(id=family_id, name=body.name)
        db.add(family)
        db.add(FamilyMember(family=family, user_id=user.id, role=MemberRole.owner,
                            name=body.owner_name, phone=user.phone))
        db.commit()
        return family

    family, _ = once(db, Family, family_id, create)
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
               user: User = Depends(get_current_user), db: Session = Depends(get_db),
               key: ActionKey = None) -> ParentOut:
    require_family(db, user, family_id, owner=True)
    parent_id = id_for(user, f"parent in {family_id}", key)

    def add() -> Parent:
        parent = Parent(id=parent_id, family_id=family_id, **body.model_dump())
        db.add(parent)
        db.commit()
        return parent

    parent, _ = once(db, Parent, parent_id, add)
    return ParentOut.model_validate(parent)


@router.get("/parents/{parent_id}")
def get_parent(parent_id: uuid.UUID, user: User = Depends(get_current_user),
               db: Session = Depends(get_db)) -> ParentOut:
    """One parent's profile: for family members, and for the parent themselves
    (their home screen needs their language, consent and dose times)."""
    return ParentOut.model_validate(require_parent(db, user, parent_id, allow_self=True))


def member_out(member: FamilyMember) -> MemberOut:
    return MemberOut(id=member.id, name=member.name, role=member.role.value, phone=member.phone,
                     telegram_connected=member.telegram_chat_id is not None,
                     has_login=member.user_id is not None)


@router.get("/families/{family_id}/members")
def list_members(family_id: uuid.UUID, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)) -> list[MemberOut]:
    require_family(db, user, family_id)
    return [member_out(m) for m in accounts.family_members(db, family_id)]


@router.post("/families/{family_id}/caregivers", status_code=status.HTTP_201_CREATED)
def add_caregiver(family_id: uuid.UUID, body: CaregiverCreate,
                  user: User = Depends(get_current_user), db: Session = Depends(get_db),
                  key: ActionKey = None) -> MemberOut:
    """The earner invites a caregiver by phone. Their login links when that phone signs in."""
    require_family(db, user, family_id, owner=True)
    member_id = id_for(user, f"caregiver in {family_id}", key)

    def add() -> FamilyMember:
        taken = db.scalar(select(FamilyMember).where(FamilyMember.family_id == family_id,
                                                     FamilyMember.phone == body.phone))
        if taken is not None:
            raise HTTPException(status.HTTP_409_CONFLICT,
                                "This phone number is already in the family")
        member = FamilyMember(id=member_id, family_id=family_id, role=MemberRole.caregiver,
                              name=body.name, phone=body.phone)
        db.add(member)
        db.commit()
        return member

    member, _ = once(db, FamilyMember, member_id, add)
    return member_out(member)
