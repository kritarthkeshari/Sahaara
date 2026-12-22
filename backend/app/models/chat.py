"""chat_turns: one row per question asked in the chat assistant (S13).

It holds who asked, when, and how the question ended (answered, refused, an
emergency, which guardrail replaced the reply), so the daily limit can be
counted and the guardrails measured. It deliberately stores **no question or
reply text**: the conversation lives only in the user's browser.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, SmallInteger, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class ChatTurn(Base):
    __tablename__ = "chat_turns"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    family_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("families.id"), index=True)
    role: Mapped[str] = mapped_column(String(10))  # earner | parent
    # answer | not_found | refused | see_doctor | emergency | error, or reply: a parent's
    # answer to a reminder, which the bot's rules handled instead of the assistant
    kind: Mapped[str] = mapped_column(String(20))
    # Which guardrail replaced the model's reply, if one did (emergency_words,
    # dose_change, phone_number, ...). None: the reply is the model's own.
    guardrail: Mapped[str | None] = mapped_column(String(30), nullable=True)
    model_calls: Mapped[int] = mapped_column(SmallInteger)  # 0 when the safety net answered
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(),
                                                 index=True)
