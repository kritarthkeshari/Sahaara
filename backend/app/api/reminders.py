"""Today's doses and the family's alerts, for the dashboard (S7, S8)."""

import uuid
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.access import membership, require_family, require_parent
from app.auth import get_current_user
from app.db import get_db
from app.models import Alert, AlertStatus, DoseEvent, User
from app.schemas import AlertOut, DoseEventOut

router = APIRouter(prefix="/api/v1", tags=["reminders"])


@router.get("/parents/{parent_id}/dose-events")
def list_dose_events(parent_id: uuid.UUID, day: date | None = None,
                     user: User = Depends(get_current_user),
                     db: Session = Depends(get_db)) -> list[DoseEventOut]:
    """The doses of one day in the parent's time zone (default: their today)."""
    parent = require_parent(db, user, parent_id)
    zone = ZoneInfo(parent.timezone)
    day = day or datetime.now(zone).date()
    start = datetime.combine(day, time(0, 0), tzinfo=zone).astimezone(UTC)
    events = db.scalars(
        select(DoseEvent)
        .where(DoseEvent.parent_id == parent.id, DoseEvent.scheduled_at >= start,
               DoseEvent.scheduled_at < start + timedelta(days=1))
        .options(joinedload(DoseEvent.medicine))
        .order_by(DoseEvent.scheduled_at)
    ).all()
    return [DoseEventOut(id=e.id, medicine_name=e.medicine.name, strength=e.medicine.strength,
                         slot=e.slot, scheduled_at=e.scheduled_at, status=e.status,
                         reminded_at=e.reminded_at, followed_up_at=e.followed_up_at,
                         resolved_at=e.resolved_at)
            for e in events]


@router.get("/families/{family_id}/alerts")
def list_alerts(family_id: uuid.UUID, only_open: bool = False,
                user: User = Depends(get_current_user),
                db: Session = Depends(get_db)) -> list[AlertOut]:
    require_family(db, user, family_id)
    query = select(Alert).where(Alert.family_id == family_id)
    if only_open:
        query = query.where(Alert.status == AlertStatus.open)
    alerts = db.scalars(query.order_by(Alert.created_at.desc()).limit(50)).all()
    return [AlertOut.model_validate(a) for a in alerts]


@router.post("/alerts/{alert_id}/acknowledge")
def acknowledge_alert(alert_id: uuid.UUID, user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)) -> AlertOut:
    """Any family member can acknowledge. Doing it twice is harmless (keeps the first)."""
    alert = db.get(Alert, alert_id)
    if alert is None or membership(db, user, alert.family_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Alert not found")
    if alert.status == AlertStatus.open:
        alert.status = AlertStatus.acknowledged
        alert.acknowledged_by = user.id
        alert.acknowledged_at = datetime.now(UTC)
        db.commit()
    return AlertOut.model_validate(alert)
