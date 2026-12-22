"""Home remedies for the parent's diagnoses (S18): a fixed list, checked against their records.

For the earner and caregivers: they decide what to try and what to ask the
doctor. It isn't on the parent's own screen. Reading it changes nothing.
"""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.access import require_parent
from app.auth import get_current_user
from app.db import get_db
from app.models import HistoryEntry, HistoryKind, User
from app.schemas import HomeRemediesOut
from app.services import home_remedies
from app.services.prescription_check import current_medicines, recorded_allergies
from app.services.prescription_flow import today_for

router = APIRouter(prefix="/api/v1", tags=["remedies"])


@router.get("/parents/{parent_id}/remedies")
def get_remedies(parent_id: uuid.UUID, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)) -> HomeRemediesOut:
    parent = require_parent(db, user, parent_id)
    # Only what's true now: no past diagnoses, no stopped medicines.
    conditions = db.scalars(select(HistoryEntry.title).where(
        HistoryEntry.parent_id == parent_id, HistoryEntry.kind == HistoryKind.condition,
        HistoryEntry.until.is_(None)).order_by(HistoryEntry.created_at)).all()
    medicines = [m.name for m in current_medicines(db, parent_id, today_for(parent))]
    report = home_remedies.report(
        # Once each, even if the family typed one twice or it's on two prescriptions.
        list(dict.fromkeys(conditions)), list(dict.fromkeys(medicines)),
        recorded_allergies(db, parent_id))
    return HomeRemediesOut.model_validate(report)
