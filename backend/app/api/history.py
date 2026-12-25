"""The parent's medical history (S15): conditions, allergies, operations, medicines, key facts.

The earner writes it; caregivers read it, because they are the ones at the
door or the hospital, and so does the parent it's about. Everything
is typed by the family: no AI reads or writes here.
"""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.access import require_medicine, require_parent
from app.api.idempotency import ActionKey, id_for, once
from app.auth import get_current_user
from app.db import get_db
from app.models import HealthProfile, HistoryEntry, HistoryKind, Medicine, Parent, User
from app.schemas import (
    HealthProfileBody,
    HistoryEntryBody,
    HistoryEntryCreate,
    HistoryEntryOut,
    HistoryMedicineOut,
    HistoryOut,
    MedicineBackground,
)
from app.services import medical_history

router = APIRouter(prefix="/api/v1", tags=["history"])


def require_entry(db: Session, user: User, entry_id: uuid.UUID) -> HistoryEntry:
    """An entry the login may change: the family owner only. Unreachable ones are a 404."""
    entry = db.get(HistoryEntry, entry_id)
    if entry is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "History entry not found")
    try:
        require_parent(db, user, entry.parent_id, owner=True)
    except HTTPException as exc:
        if exc.status_code == status.HTTP_404_NOT_FOUND:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "History entry not found") from exc
        raise
    return entry


def require_own_medicine(db: Session, user: User, medicine_id: uuid.UUID
                         ) -> tuple[Medicine, Parent]:
    medicine, parent = require_medicine(db, user, medicine_id)
    require_parent(db, user, parent.id, owner=True)
    return medicine, parent


@router.get("/parents/{parent_id}/history")
def get_history(parent_id: uuid.UUID, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)) -> HistoryOut:
    require_parent(db, user, parent_id, allow_self=True)
    entries = db.scalars(select(HistoryEntry).where(HistoryEntry.parent_id == parent_id)
                         .order_by(HistoryEntry.since.desc().nulls_last(),
                                   HistoryEntry.created_at)).all()
    # Stopped medicines too: they are part of the history.
    medicines = db.scalars(select(Medicine).where(Medicine.parent_id == parent_id)
                           .order_by(Medicine.created_at)).all()
    profile = db.get(HealthProfile, parent_id)
    return HistoryOut(
        profile=HealthProfileBody.model_validate(profile, from_attributes=True)
        if profile else HealthProfileBody(),
        entries=[HistoryEntryOut.model_validate(e) for e in entries],
        medicines=[HistoryMedicineOut.model_validate(m) for m in medicines],
    )


@router.put("/parents/{parent_id}/health-profile")
def save_profile(parent_id: uuid.UUID, body: HealthProfileBody,
                 user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)) -> HealthProfileBody:
    require_parent(db, user, parent_id, owner=True)
    profile = db.get(HealthProfile, parent_id)
    if profile is None:
        profile = HealthProfile(parent_id=parent_id)
        db.add(profile)
    for field, value in body.model_dump().items():
        setattr(profile, field, value)
    profile.updated_by = user.id
    db.commit()
    return body


@router.post("/parents/{parent_id}/history", status_code=status.HTTP_201_CREATED)
def add_entry(parent_id: uuid.UUID, body: HistoryEntryCreate,
              user: User = Depends(get_current_user), db: Session = Depends(get_db),
              key: ActionKey = None) -> HistoryEntryOut:
    require_parent(db, user, parent_id, owner=True)
    entry_id = id_for(user, f"history entry for {parent_id}", key)

    def add() -> HistoryEntry:
        entry = HistoryEntry(id=entry_id, parent_id=parent_id, created_by=user.id,
                             **body.model_dump())
        db.add(entry)
        db.commit()
        db.refresh(entry)
        return entry

    entry, _ = once(db, HistoryEntry, entry_id, add)
    return HistoryEntryOut.model_validate(entry)


@router.put("/history/{entry_id}")
def change_entry(entry_id: uuid.UUID, body: HistoryEntryBody,
                 user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)) -> HistoryEntryOut:
    entry = require_entry(db, user, entry_id)
    for field, value in body.model_dump().items():
        setattr(entry, field, value)
    db.commit()
    return HistoryEntryOut.model_validate(entry)


@router.delete("/history/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_entry(entry_id: uuid.UUID, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)) -> Response:
    """For an entry added by mistake. Medicines linked to it stay, without the link."""
    db.delete(require_entry(db, user, entry_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/medicines/{medicine_id}/background")
def save_background(medicine_id: uuid.UUID, body: MedicineBackground,
                    user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)) -> HistoryMedicineOut:
    """Since when the parent takes it, and which condition it's for. Reminders don't change."""
    medicine, parent = require_own_medicine(db, user, medicine_id)
    if body.condition_id is not None:
        condition = db.get(HistoryEntry, body.condition_id)
        if (condition is None or condition.parent_id != parent.id
                or condition.kind != HistoryKind.condition):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                                "Choose one of this parent's conditions")
    medicine.taking_since = body.taking_since
    medicine.condition_id = body.condition_id
    db.commit()
    return HistoryMedicineOut.model_validate(medicine)


@router.post("/medicines/{medicine_id}/stop")
def stop_medicine(medicine_id: uuid.UUID, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)) -> HistoryMedicineOut:
    """The parent no longer takes it: reminders end and it moves to past medicines."""
    medicine, parent = require_own_medicine(db, user, medicine_id)
    if not medicine.active:
        raise HTTPException(status.HTTP_409_CONFLICT, "This medicine is already stopped")
    medical_history.stop_medicine(db, medicine, parent, user, datetime.now(UTC))
    return HistoryMedicineOut.model_validate(medicine)
