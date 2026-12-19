"""What the dashboard shows beyond doses and alerts.

- GET /parents/{id}/messages: the parent's conversation with the bot, newest
  first. Our messages are shown as the parent saw them (rendered from the
  template); for the parent's replies only what we understood is shown,
  because their text is never stored (privacy guardrail).
- GET /ops/metrics (S9, requirement 8): LLM calls with latency, tokens and
  cost, the error counts (failed LLM calls, failed sends), and the SOS alarm:
  how many, false alarms, and the median minutes to the first acknowledgement.
  Owners only.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.access import require_parent
from app.auth import get_current_user
from app.db import get_db
from app.models import (
    Alert,
    AlertKind,
    AlertStatus,
    FamilyMember,
    InboundMessage,
    LlmCall,
    LlmCallStatus,
    MemberRole,
    MessageStatus,
    OutboundMessage,
    User,
)
from app.schemas import MessageLogItem, OpsMetrics
from app.services.message_texts import render

router = APIRouter(prefix="/api/v1", tags=["activity"])


def message_text(template: str, language: str, params: dict) -> str:
    try:
        return render(template, language, params)[0]
    except (KeyError, IndexError, ValueError):
        return f"({template})"  # an old template name or missing params: still show something


@router.get("/parents/{parent_id}/messages")
def parent_messages(parent_id: uuid.UUID, limit: int = 50,
                    user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)) -> list[MessageLogItem]:
    parent = require_parent(db, user, parent_id)
    limit = max(1, min(limit, 200))

    sent = db.scalars(select(OutboundMessage).where(OutboundMessage.parent_id == parent.id)
                      .order_by(OutboundMessage.created_at.desc()).limit(limit)).all()
    received = db.scalars(select(InboundMessage).where(InboundMessage.parent_id == parent.id)
                          .order_by(InboundMessage.created_at.desc()).limit(limit)).all()

    # Ordered by when each row was stored (created_at, set by the database), so a
    # reply always sorts after the message it answers. `at` shows the send time.
    rows = [(m.created_at, MessageLogItem(
                direction="out", at=m.sent_at or m.created_at, kind=m.kind.value,
                text=message_text(m.template, parent.language, m.params),
                status=m.status.value, error=m.last_error))
            for m in sent]
    rows += [(m.created_at, MessageLogItem(direction="in", at=m.created_at, kind=m.kind.value,
                                           intent=m.intent, intent_source=m.intent_source))
             for m in received]
    rows.sort(key=lambda row: row[0], reverse=True)
    return [item for _, item in rows[:limit]]


def counts(db: Session, column) -> dict[str, int]:
    rows = db.execute(select(column, func.count()).group_by(column)).all()
    return {getattr(key, "value", str(key)): n for key, n in rows}


@router.get("/ops/metrics")
def ops_metrics(user: User = Depends(get_current_user),
                db: Session = Depends(get_db)) -> OpsMetrics:
    is_owner = db.scalar(select(func.count()).select_from(FamilyMember)
                         .where(FamilyMember.user_id == user.id,
                                FamilyMember.role == MemberRole.owner))
    if not is_owner:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only a family owner can see this")

    total, avg, p50, p95, tokens_in, tokens_out, cost = db.execute(select(
        func.count(LlmCall.id),
        func.avg(LlmCall.latency_ms),
        func.percentile_cont(0.5).within_group(LlmCall.latency_ms),
        func.percentile_cont(0.95).within_group(LlmCall.latency_ms),
        func.coalesce(func.sum(LlmCall.input_tokens), 0),
        func.coalesce(func.sum(LlmCall.output_tokens), 0),
        func.coalesce(func.sum(LlmCall.cost_usd), 0),
    )).one()

    by_status = counts(db, LlmCall.status)
    messages = counts(db, OutboundMessage.status)
    sos_total, sos_open, false_alarms, ack_median = db.execute(select(
        func.count(Alert.id),
        func.count(Alert.id).filter(Alert.status == AlertStatus.open),
        func.count(Alert.id).filter(Alert.resolution == "false_alarm"),
        func.percentile_cont(0.5).within_group(
            func.extract("epoch", Alert.acknowledged_at - Alert.created_at) / 60),
    ).where(Alert.kind == AlertKind.sos)).one()
    return OpsMetrics(
        llm_calls=total,
        llm_by_purpose=counts(db, LlmCall.purpose),
        llm_by_status=by_status,
        latency_ms_avg=float(avg) if avg is not None else None,
        latency_ms_p50=float(p50) if p50 is not None else None,
        latency_ms_p95=float(p95) if p95 is not None else None,
        input_tokens=tokens_in,
        output_tokens=tokens_out,
        cost_usd=float(cost),
        messages_by_status=messages,
        inbound_messages=db.scalar(select(func.count()).select_from(InboundMessage)),
        llm_errors=sum(n for s, n in by_status.items() if s != LlmCallStatus.ok.value),
        failed_sends=messages.get(MessageStatus.failed.value, 0),
        sos_alerts=sos_total,
        sos_open=sos_open,
        sos_false_alarms=false_alarms,
        sos_ack_minutes_median=float(ack_median) if ack_median is not None else None,
    )
