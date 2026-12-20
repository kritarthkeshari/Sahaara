"""The chat assistant (S13): one endpoint, for the earner and the parents.

The browser keeps the conversation and sends the new question with the last
few messages. The login's verified role decides what the assistant can read
(chat_tools.Asker): the earner sees every parent in the family, a parent only
themselves, and a caregiver has no chat. Nothing said in the chat is stored:
one chat_turns row per question keeps only the role, the kind of answer, the
guardrail that fired and the number of model calls, for the daily limit and
the metrics. LLM calls are linked to that row through llm_calls.related_id.
"""

import uuid
from datetime import UTC, datetime, time
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.config import get_settings
from app.db import get_db
from app.models import ChatTurn, User
from app.schemas import ChatReply, ChatRequest
from app.services import accounts, chat_assistant, chat_tools
from app.services.messaging import get_gateway

router = APIRouter(prefix="/api/v1", tags=["chat"])

LIMIT_ZONE = ZoneInfo("Asia/Kolkata")  # the daily limit starts again at midnight India time


@router.post("/chat")
def ask(body: ChatRequest, user: User = Depends(get_current_user),
        db: Session = Depends(get_db)) -> ChatReply:
    """Answer one question from the family's own records."""
    role = next((r for r in accounts.roles_for(db, user)
                 if r.role == body.role and r.family_id == body.family_id), None)
    if role is None or role.role not in ("earner", "parent"):
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            "The chat is for the family owner and the parents of this family")
    asker = chat_tools.asker_for(db, user, role)
    question = body.messages[-1].text
    now = datetime.now(UTC)

    # The limit caps spending on the model. A parent's emergency message never
    # reaches the model, so it is always handled, however many questions came before.
    if (not chat_assistant.keyword_emergency(asker, question)
            and questions_today(db, user, now) >= get_settings().chat_daily_limit):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            "That's the most questions for today. Ask again after midnight.")

    turn_id = uuid.uuid4()
    result = chat_assistant.answer(
        db, asker, [chat_assistant.ChatMessage(m.role, m.text) for m in body.messages],
        now=now, gateway=get_gateway(), related_id=turn_id)
    db.add(ChatTurn(id=turn_id, user_id=user.id, family_id=asker.family.id, role=asker.role,
                    kind=result.kind, guardrail=result.guardrail,
                    model_calls=len(result.calls)))
    db.commit()
    return ChatReply(reply=result.reply, kind=result.kind, guardrail=result.guardrail,
                     sos_raised=result.sos_raised)


def questions_today(db: Session, user: User, now: datetime) -> int:
    midnight = datetime.combine(now.astimezone(LIMIT_ZONE).date(), time(0, 0),
                                tzinfo=LIMIT_ZONE)
    return db.scalar(select(func.count()).select_from(ChatTurn)
                     .where(ChatTurn.user_id == user.id, ChatTurn.created_at >= midnight))
