"""The logged-in person: their roles, their SOS alarms, and the parent's help button (S10, S12)."""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.access import require_parent
from app.auth import get_current_user
from app.config import get_settings
from app.db import get_db
from app.models import (
    Alert,
    AlertKind,
    AlertStatus,
    FamilyMember,
    OutboundMessage,
    Parent,
    User,
)
from app.schemas import (
    AlarmCall,
    AlarmContact,
    AlarmDelivery,
    AlarmOut,
    AlertOut,
    ConsentRequest,
    MeOut,
    ParentOut,
    RoleOut,
)
from app.services import accounts, chatbox, replies, sos
from app.services.messaging import get_gateway
from app.services.outbox import reach, why_failed

router = APIRouter(prefix="/api/v1", tags=["me"])


@router.get("/me")
def who_am_i(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> MeOut:
    """Links any invites waiting for this phone, then lists every role this login has."""
    accounts.claim_invites(db, user)
    roles = [RoleOut(**vars(role)) for role in accounts.roles_for(db, user)]
    return MeOut(user_id=user.id, phone=user.phone, roles=roles,
                 telegram=get_settings().telegram_on)


@router.get("/me/alarms")
def my_alarms(user: User = Depends(get_current_user),
              db: Session = Depends(get_db)) -> list[AlarmOut]:
    """Open SOS alerts in every family this login is a member of (earner or caregiver).

    The dashboard asks every few seconds and rings while this list isn't empty. Asking
    marks this login's own SOS messages as opened, so the others can see it reached them.
    """
    mine = db.scalars(select(FamilyMember).where(FamilyMember.user_id == user.id)).all()
    if not mine:
        return []
    alerts = db.scalars(select(Alert).where(Alert.family_id.in_([m.family_id for m in mine]),
                                            Alert.kind == AlertKind.sos,
                                            Alert.status == AlertStatus.open)
                        .order_by(Alert.created_at)).all()
    if alerts:
        chatbox.mark_opened(db, OutboundMessage.member_id.in_([m.id for m in mine]),
                            OutboundMessage.alert_id.in_([a.id for a in alerts]))
    return [alarm_out(db, user, alert) for alert in alerts]


def alarm_out(db: Session, user: User, alert: Alert) -> AlarmOut:
    parent = db.get(Parent, alert.parent_id)
    members = accounts.family_members(db, alert.family_id)
    contacts = [AlarmContact(name=parent.name, role="parent", phone=parent.phone)]
    contacts += [AlarmContact(name=m.name, role=m.role.value, phone=m.phone)
                 for m in members if m.user_id != user.id]
    # Later ones replace earlier ones here, so it's the latest message to each member.
    latest = {m.member_id: m for m in db.scalars(
        select(OutboundMessage).where(OutboundMessage.alert_id == alert.id,
                                      OutboundMessage.template == "sos_alert")
        .order_by(OutboundMessage.created_at))}
    deliveries = [AlarmDelivery(member_name=m.name, status=reach(latest[m.id]),
                                error=why_failed(latest[m.id]))
                  for m in members if m.id in latest]
    first, *again = sos.calls(alert)
    return AlarmOut(id=alert.id, family_id=alert.family_id, parent_id=parent.id,
                    parent_name=parent.name, text=first["text"], source=first["source"],
                    created_at=alert.created_at, again=[AlarmCall(**call) for call in again],
                    notify_count=alert.notify_count,
                    contacts=contacts, deliveries=deliveries)


@router.post("/parents/{parent_id}/sos", status_code=status.HTTP_201_CREATED)
def press_help_button(parent_id: uuid.UUID, user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)) -> AlertOut:
    """The parent's own help button. Only the parent themselves can press it."""
    parent = require_self(db, user, parent_id, "press the help button")
    alert = sos.raise_sos(db, get_gateway(), datetime.now(UTC), parent,
                          sos.HELP_BUTTON_TEXT, source="web_button")
    return AlertOut.model_validate(alert)


def require_self(db: Session, user: User, parent_id: uuid.UUID, action: str) -> Parent:
    parent = require_parent(db, user, parent_id, allow_self=True)
    if parent.user_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, f"Only the parent can {action}")
    return parent


@router.post("/parents/{parent_id}/consent")
def set_own_consent(parent_id: uuid.UUID, body: ConsentRequest,
                    user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)) -> ParentOut:
    """The parent says yes or no to reminders in the app. The bot confirms it in the chat.

    Only the parent themselves: the earner can't give consent for them.
    """
    parent = require_self(db, user, parent_id, "give or withdraw consent")
    replies.set_consent(db, get_gateway(), datetime.now(UTC), parent, granted=body.granted)
    return ParentOut.model_validate(parent)
