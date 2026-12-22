"""The app's chat: the bot's messages (S19) and the chat assistant (S13).

  GET  /chat/messages  this login's own conversation with the bot
  GET  /chat/unopened  how many of its messages wait (the number on the Chat tab)
  POST /chat/tap       a button under a reminder ("I took it", "Not yet")
  POST /chat           a typed message: a parent's reply, or a question for the assistant

The login's verified role decides everything. A parent and every family member
read only their own messages. The assistant is for the earner, who can ask about
every parent in the family, and for a parent, who can ask only about themselves;
a caregiver gets the messages but can't type.

Nothing typed is stored. The browser keeps the conversation with the assistant and
sends the new question with the last few messages. One chat_turns row per typed
message keeps only the role, the kind of answer, the guardrail that fired and the
number of model calls, for the daily limit and the metrics. Model calls are linked
to that row through llm_calls.related_id.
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
from app.models import ChatTurn, ConsentStatus, FamilyMember, Parent, User
from app.schemas import ChatMessageOut, ChatReply, ChatRequest, ChatTap, UnopenedOut
from app.services import accounts, chat_assistant, chat_tools, chatbox
from app.services.messaging import get_gateway

router = APIRouter(prefix="/api/v1", tags=["chat"])

LIMIT_ZONE = ZoneInfo("Asia/Kolkata")  # the daily limit starts again at midnight India time
LIMIT_TEXT = {
    "earner": "That's the most questions for today. Ask again after midnight.",
    "parent": "आज के लिए लिखने की सीमा पूरी हो गई। बटन और लाल मदद बटन चलते रहेंगे। · That's the "
              "most typed messages for today. The buttons and the red help button still work.",
}


def role_or_403(db: Session, user: User, name: str, family_id: uuid.UUID) -> accounts.Role:
    """The role the browser asked for, if this login really has it in this family."""
    role = next((r for r in accounts.roles_for(db, user)
                 if r.role == name and r.family_id == family_id), None)
    if role is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You don't have this role in this family")
    return role


def person_for(db: Session, user: User, role: accounts.Role) -> Parent | FamilyMember:
    """Whose messages this login reads: the parent, or the family member."""
    if role.role == "parent":
        return db.get(Parent, role.parent_id)
    return db.scalar(select(FamilyMember).where(FamilyMember.family_id == role.family_id,
                                                FamilyMember.user_id == user.id))


def open_chat(db: Session, person: Parent | FamilyMember, now: datetime) -> list[ChatMessageOut]:
    """The conversation as it stands, for a page that is about to show it (so it's opened)."""
    lines = chatbox.lines_for(db, person, now)
    chatbox.mark_opened(db, chatbox.belongs_to(person))
    return [ChatMessageOut.model_validate(line) for line in lines]


@router.get("/chat/messages")
def read_messages(role: str, family_id: uuid.UUID, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)) -> list[ChatMessageOut]:
    person = person_for(db, user, role_or_403(db, user, role, family_id))
    return open_chat(db, person, datetime.now(UTC))


@router.get("/chat/unopened")
def count_unopened(role: str, family_id: uuid.UUID, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)) -> UnopenedOut:
    person = person_for(db, user, role_or_403(db, user, role, family_id))
    return UnopenedOut(count=chatbox.unopened(db, person))


@router.post("/chat/tap")
def tap_button(body: ChatTap, user: User = Depends(get_current_user),
               db: Session = Depends(get_db)) -> list[ChatMessageOut]:
    """The parent tapped a button under a reminder. Rules only, no AI."""
    role = role_or_403(db, user, body.role, body.family_id)
    if role.role != "parent":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the parent answers their reminders")
    parent = person_for(db, user, role)
    now = datetime.now(UTC)
    chatbox.tap(db, get_gateway(), now, parent, body.data)
    return open_chat(db, parent, now)


@router.post("/chat")
def ask(body: ChatRequest, user: User = Depends(get_current_user),
        db: Session = Depends(get_db)) -> ChatReply:
    """A typed message. For a parent the bot's rules look first (STOP, emergency words, a
    reply to a reminder). Anything else is a question, answered from the family's records."""
    role = role_or_403(db, user, body.role, body.family_id)
    if role.role == "caregiver":
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            "The chat assistant is for the family owner and the parents")
    asker = chat_tools.asker_for(db, user, role)
    parent = asker.parents[0] if role.role == "parent" else None
    question = body.messages[-1].text
    now, gateway = datetime.now(UTC), get_gateway()

    # A parent's STOP and emergency words never reach the AI, so nothing below blocks them.
    if parent is None or chatbox.needs_ai(question):
        if parent is not None and parent.consent_status != ConsentStatus.granted:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Say yes to the messages first")
        if questions_today(db, user, now) >= get_settings().chat_daily_limit:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, LIMIT_TEXT[role.role])

    turn = ChatTurn(id=uuid.uuid4(), user_id=user.id, family_id=role.family_id, role=role.role,
                    model_calls=0)
    handled = None
    if parent is not None:
        handled, turn.model_calls = chatbox.read_typed(db, gateway, now, parent, question,
                                                       turn.id)
    if handled is not None:
        # The bot has already answered: its message is in the chat, so there's no `reply`.
        reply, sos_raised = None, handled.intent == "help"
        turn.kind = "emergency" if sos_raised else "reply"
        turn.guardrail = "emergency_words" if handled.intent_source == "safety_net" else None
    else:
        result = chat_assistant.answer(
            db, asker, [chat_assistant.ChatMessage(m.role, m.text) for m in body.messages],
            now=now, gateway=gateway, related_id=turn.id)
        reply, sos_raised = result.reply, result.sos_raised
        turn.kind, turn.guardrail = result.kind, result.guardrail
        turn.model_calls += len(result.calls)
    db.add(turn)
    db.commit()
    return ChatReply(reply=reply, kind=turn.kind, guardrail=turn.guardrail,
                     sos_raised=sos_raised, message_id=handled.id if handled else None,
                     messages=open_chat(db, person_for(db, user, role), now))


def questions_today(db: Session, user: User, now: datetime) -> int:
    """Typed messages from this login since midnight, replies included."""
    midnight = datetime.combine(now.astimezone(LIMIT_ZONE).date(), time(0, 0),
                                tzinfo=LIMIT_ZONE)
    return db.scalar(select(func.count()).select_from(ChatTurn)
                     .where(ChatTurn.user_id == user.id, ChatTurn.created_at >= midnight))
