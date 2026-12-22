"""Telegram: the webhook (production) and the Start links (dashboard).

While Telegram is switched off (MESSAGING_BACKEND=chat) every endpoint here answers 404
and none of them is listed in the API docs.
"""

import hmac
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.access import require_family, require_parent
from app.auth import get_current_user
from app.config import get_settings
from app.db import get_db
from app.models import FamilyMember, User
from app.services import linking, replies
from app.services.messaging import get_gateway


def telegram_only() -> None:
    if not get_settings().telegram_on:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not Found")


router = APIRouter(prefix="/api/v1", tags=["telegram"], dependencies=[Depends(telegram_only)],
                   include_in_schema=get_settings().telegram_on)


class TelegramLink(BaseModel):
    url: str
    connected: bool


@router.post("/webhooks/telegram")
async def telegram_webhook(request: Request, db: Session = Depends(get_db),
                           x_telegram_bot_api_secret_token: str | None = Header(default=None)
                           ) -> dict:
    """Telegram calls this for every update. The secret header proves it's Telegram
    (set with setWebhook's secret_token); anything else gets 401."""
    secret = get_settings().telegram_webhook_secret
    sent = x_telegram_bot_api_secret_token or ""
    if not secret or not hmac.compare_digest(sent.encode(), secret.encode()):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Bad webhook secret")
    update = await request.json()
    result = replies.handle_update(db, update, get_gateway(), datetime.now(UTC))
    return {"ok": True, "result": result}


def link_or_503(db: Session, person) -> str:
    try:
        return linking.start_link(db, person)
    except ValueError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                            "Telegram is not configured") from exc


@router.get("/parents/{parent_id}/telegram-link")
def parent_telegram_link(parent_id: uuid.UUID, user: User = Depends(get_current_user),
                         db: Session = Depends(get_db)) -> TelegramLink:
    """The link to send to the parent. Owner only: whoever opens it gets the reminders."""
    parent = require_parent(db, user, parent_id, owner=True)
    return TelegramLink(url=link_or_503(db, parent),
                        connected=parent.telegram_chat_id is not None)


@router.get("/families/{family_id}/telegram-link")
def my_telegram_link(family_id: uuid.UUID, user: User = Depends(get_current_user),
                     db: Session = Depends(get_db)) -> TelegramLink:
    """Your own link, so family alerts reach you on Telegram."""
    require_family(db, user, family_id)
    member = db.scalar(select(FamilyMember).where(FamilyMember.family_id == family_id,
                                                  FamilyMember.user_id == user.id))
    return TelegramLink(url=link_or_503(db, member),
                        connected=member.telegram_chat_id is not None)
