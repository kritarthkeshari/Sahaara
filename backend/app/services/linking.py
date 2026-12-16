"""Connecting a Telegram chat to a parent or a family member.

The dashboard shows a Start link: https://t.me/<bot>?start=<code>
  - code "p_<token>" links a parent, "m_<token>" links a family member
  - Telegram then sends the bot "/start p_<token>" from that person's chat
  - the token is cleared once used, so a forwarded or leaked link can't take
    over the chat later; the dashboard makes a fresh one if needed
"""

import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import FamilyMember, Parent


def new_token() -> str:
    # 16 random bytes; URL-safe characters only, which Telegram's start parameter allows.
    return secrets.token_urlsafe(16)


def start_link(db: Session, person: Parent | FamilyMember) -> str:
    """The Start link for a parent or member (makes a token if there isn't one)."""
    username = get_settings().telegram_bot_username
    if not username:
        raise ValueError("TELEGRAM_BOT_USERNAME is not set")
    if not person.telegram_link_token:
        person.telegram_link_token = new_token()
        db.commit()
    prefix = "p" if isinstance(person, Parent) else "m"
    return f"https://t.me/{username}?start={prefix}_{person.telegram_link_token}"


def find_by_code(db: Session, code: str) -> Parent | FamilyMember | None:
    prefix, _, token = code.partition("_")
    if not token:
        return None
    model = {"p": Parent, "m": FamilyMember}.get(prefix)
    if model is None:
        return None
    return db.scalar(select(model).where(model.telegram_link_token == token))


def link_chat(db: Session, person: Parent | FamilyMember, chat_id: int) -> None:
    """Point this person at the chat; unlink the chat from anyone else of the same kind."""
    model = type(person)
    previous = db.scalar(select(model).where(model.telegram_chat_id == chat_id,
                                             model.id != person.id))
    if previous is not None:
        previous.telegram_chat_id = None
        db.flush()
    person.telegram_chat_id = chat_id
    person.telegram_link_token = None  # one-time
    db.commit()
