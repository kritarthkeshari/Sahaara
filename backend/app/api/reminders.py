"""Doses, adherence and the family's alerts, for the dashboards (S7, S8, S10, S12)."""

import uuid
from collections import Counter
from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Body, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.access import acting_as, membership, require_dose, require_family, require_parent
from app.auth import get_current_user
from app.db import get_db
from app.models import Alert, AlertKind, AlertStatus, DoseEvent, DoseStatus, User
from app.schemas import AcknowledgeRequest, AdherenceDay, AlertOut, DoseEventOut
from app.services import doses as dose_rules
from app.services import sos
from app.services.messaging import get_gateway

router = APIRouter(prefix="/api/v1", tags=["reminders"])

# Who marked a dose taken, by role (stored in dose_events.confirmed_via).
VIA_FOR_ROLE = {"parent": "web_parent", "caregiver": "web_caregiver", "earner": "web_earner"}
DAY_BUCKET = {DoseStatus.taken: "taken", DoseStatus.unconfirmed: "missed",
              DoseStatus.not_taken: "missed", DoseStatus.skipped: "not_sent",
              DoseStatus.scheduled: "pending", DoseStatus.reminded: "pending"}


def dose_out(e: DoseEvent) -> DoseEventOut:
    return DoseEventOut(id=e.id, medicine_name=e.medicine.name, strength=e.medicine.strength,
                        slot=e.slot, scheduled_at=e.scheduled_at, status=e.status,
                        reminded_at=e.reminded_at, followed_up_at=e.followed_up_at,
                        resolved_at=e.resolved_at, confirmed_via=e.confirmed_via)


@router.get("/parents/{parent_id}/dose-events")
def list_dose_events(parent_id: uuid.UUID, day: date | None = None,
                     user: User = Depends(get_current_user),
                     db: Session = Depends(get_db)) -> list[DoseEventOut]:
    """The doses of one day in the parent's time zone (default: their today)."""
    parent = require_parent(db, user, parent_id, allow_self=True)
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
    return [dose_out(e) for e in events]


@router.post("/dose-events/{dose_id}/confirm")
def confirm_dose(dose_id: uuid.UUID, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)) -> DoseEventOut:
    """The parent's "I took it", a caregiver's "I gave it", or the earner: the dose is taken.

    Taking it twice is harmless: the first confirmation is kept.
    """
    dose, parent = require_dose(db, user, dose_id, allow_self=True)
    now = datetime.now(UTC)
    if dose.status != DoseStatus.taken:
        if not dose_rules.can_confirm(dose, now):
            raise HTTPException(status.HTTP_409_CONFLICT, "This dose isn't due yet")
        dose_rules.mark_taken(db, [dose], now, via=VIA_FOR_ROLE[acting_as(db, user, parent)],
                              user_id=user.id)
    db.refresh(dose)
    return dose_out(dose)


@router.get("/parents/{parent_id}/adherence")
def adherence(parent_id: uuid.UUID, days: int = 14, user: User = Depends(get_current_user),
              db: Session = Depends(get_db)) -> list[AdherenceDay]:
    """Dose outcomes per day for the last `days` days (today included), oldest first."""
    parent = require_parent(db, user, parent_id, allow_self=True)
    days = max(1, min(days, 90))
    zone = ZoneInfo(parent.timezone)
    today = datetime.now(zone).date()
    first = today - timedelta(days=days - 1)
    start = datetime.combine(first, time(0, 0), tzinfo=zone).astimezone(UTC)
    end = datetime.combine(today + timedelta(days=1), time(0, 0), tzinfo=zone).astimezone(UTC)
    rows = db.execute(select(DoseEvent.scheduled_at, DoseEvent.status)
                      .where(DoseEvent.parent_id == parent.id,
                             DoseEvent.scheduled_at >= start, DoseEvent.scheduled_at < end)).all()
    counts = Counter((at.astimezone(zone).date(), DAY_BUCKET[s]) for at, s in rows)
    result = []
    for offset in range(days):
        day = first + timedelta(days=offset)
        result.append(AdherenceDay(day=day, taken=counts[(day, "taken")],
                                   missed=counts[(day, "missed")],
                                   not_sent=counts[(day, "not_sent")],
                                   pending=counts[(day, "pending")]))
    return result


@router.get("/families/{family_id}/alerts")
def list_alerts(family_id: uuid.UUID, only_open: bool = False, kind: AlertKind | None = None,
                user: User = Depends(get_current_user),
                db: Session = Depends(get_db)) -> list[AlertOut]:
    require_family(db, user, family_id)
    query = select(Alert).where(Alert.family_id == family_id)
    if only_open:
        query = query.where(Alert.status == AlertStatus.open)
    if kind is not None:
        query = query.where(Alert.kind == kind)
    alerts = db.scalars(query.order_by(Alert.created_at.desc()).limit(50)).all()
    return [AlertOut.model_validate(a) for a in alerts]


@router.post("/alerts/{alert_id}/acknowledge")
def acknowledge_alert(alert_id: uuid.UUID,
                      body: Annotated[AcknowledgeRequest | None, Body()] = None,
                      user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)) -> AlertOut:
    """Any family member can acknowledge. Doing it twice is harmless (keeps the first).

    For an SOS, everyone else and the parent are told who saw it (services/sos.py).
    """
    alert = db.get(Alert, alert_id)
    member = membership(db, user, alert.family_id) if alert else None
    if alert is None or member is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Alert not found")
    resolution = body.resolution if body else "on_it"
    sos.acknowledge(db, get_gateway(), datetime.now(UTC), alert, member=member, user=user,
                    resolution=resolution)
    return AlertOut.model_validate(alert)
