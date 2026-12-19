"""Logins, roles and the people in a family (v2 scope, S10).

Three roles, always worked out from the database, never from what the browser
says about itself:

  earner     a family member with role `owner`
  caregiver  a family member with role `caregiver`
  parent     a `parents` row whose `user_id` is this login

Invites are by phone number. The earner adds a caregiver or a parent with their
phone, and that's all. When that phone logs in (phone OTP in production, so the
number is verified), `claim_invites` links the waiting rows to the login. A row
already linked to another login is never taken over.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import Family, FamilyMember, MemberRole, Parent, User

ROLE_NAMES = {MemberRole.owner: "earner", MemberRole.caregiver: "caregiver"}


@dataclass
class Role:
    role: str  # earner | caregiver | parent
    family_id: uuid.UUID
    family_name: str
    parent_id: uuid.UUID | None = None  # parent role only: which parent this login is
    parent_name: str | None = None


def claim_invites(db: Session, user: User) -> int:
    """Link family-member and parent rows invited with this login's phone. Returns how many."""
    members = db.execute(update(FamilyMember)
                         .where(FamilyMember.phone == user.phone, FamilyMember.user_id.is_(None))
                         .values(user_id=user.id))
    parents = db.execute(update(Parent)
                         .where(Parent.phone == user.phone, Parent.user_id.is_(None))
                         .values(user_id=user.id))
    db.commit()
    return members.rowcount + parents.rowcount


def roles_for(db: Session, user: User) -> list[Role]:
    """Every role this login has: earner first, then caregiver, then parent."""
    roles = [Role(role=ROLE_NAMES[member.role], family_id=family.id, family_name=family.name)
             for member, family in db.execute(
                 select(FamilyMember, Family).join(Family, FamilyMember.family_id == Family.id)
                 .where(FamilyMember.user_id == user.id).order_by(Family.created_at))]
    roles += [Role(role="parent", family_id=family.id, family_name=family.name,
                   parent_id=parent.id, parent_name=parent.name)
              for parent, family in db.execute(
                  select(Parent, Family).join(Family, Parent.family_id == Family.id)
                  .where(Parent.user_id == user.id).order_by(Parent.created_at))]
    order = {"earner": 0, "caregiver": 1, "parent": 2}
    return sorted(roles, key=lambda r: order[r.role])


def family_members(db: Session, family_id: uuid.UUID, owners_only: bool = False,
                   linked_only: bool = False) -> list[FamilyMember]:
    """The family's members, owner(s) first (they're messaged first when time matters).

    `linked_only`: only those who connected Telegram (for repeats and notices,
    so a member who never connected doesn't pile up failed sends).
    """
    query = select(FamilyMember).where(FamilyMember.family_id == family_id)
    if owners_only:
        query = query.where(FamilyMember.role == MemberRole.owner)
    if linked_only:
        query = query.where(FamilyMember.telegram_chat_id.is_not(None))
    members = list(db.scalars(query.order_by(FamilyMember.created_at)))
    return sorted(members, key=lambda m: m.role != MemberRole.owner)
