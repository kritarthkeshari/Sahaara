"""Medicine stock: what's left, days left, refills and counts (S11)."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.access import require_medicine, require_parent
from app.api.idempotency import ActionKey, id_for, once
from app.auth import get_current_user
from app.db import get_db
from app.models import Medicine, StockEntry, User
from app.schemas import CountRequest, RefillRequest, StockOut
from app.services import stock

router = APIRouter(prefix="/api/v1", tags=["stock"])


def stock_out(db: Session, medicine: Medicine, timezone: str) -> StockOut:
    today = datetime.now(ZoneInfo(timezone)).date()
    return StockOut(**vars(stock.summary(db, medicine, today)))


@router.get("/parents/{parent_id}/stock")
def parent_stock(parent_id: uuid.UUID, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)) -> list[StockOut]:
    """Every active medicine with its stock. The parent can see their own."""
    parent = require_parent(db, user, parent_id, allow_self=True)
    medicines = db.scalars(select(Medicine).where(Medicine.parent_id == parent.id,
                                                  Medicine.active.is_(True))
                           .options(selectinload(Medicine.schedules))
                           .order_by(Medicine.created_at)).all()
    return [stock_out(db, m, parent.timezone) for m in medicines]


def load_medicine(db: Session, user: User, medicine_id: uuid.UUID):
    medicine, parent = require_medicine(db, user, medicine_id)
    if not medicine.active:
        raise HTTPException(status.HTTP_409_CONFLICT, "This medicine is no longer active")
    return medicine, parent


@router.post("/medicines/{medicine_id}/refills", status_code=status.HTTP_201_CREATED)
def add_refill(medicine_id: uuid.UUID, body: RefillRequest,
               user: User = Depends(get_current_user), db: Session = Depends(get_db),
               key: ActionKey = None) -> StockOut:
    """A new strip or bottle (earner or caregiver). Starts tracking if it wasn't."""
    medicine, parent = load_medicine(db, user, medicine_id)
    entry_id = id_for(user, f"refill of {medicine.id}", key)
    once(db, StockEntry, entry_id, lambda: stock.record_refill(
        db, medicine, Decimal(str(body.units)), user, datetime.now(UTC), entry_id))
    return stock_out(db, medicine, parent.timezone)


@router.post("/medicines/{medicine_id}/stock-count")
def set_count(medicine_id: uuid.UUID, body: CountRequest,
              user: User = Depends(get_current_user),
              db: Session = Depends(get_db)) -> StockOut:
    """Someone counted what's left (earner or caregiver): the total becomes that number."""
    medicine, parent = load_medicine(db, user, medicine_id)
    stock.record_count(db, medicine, Decimal(str(body.units)), user, datetime.now(UTC))
    return stock_out(db, medicine, parent.timezone)
