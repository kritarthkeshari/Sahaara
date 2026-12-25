"""llm_calls: one row per call to Claude (observability, requirement 8).

Stores what's needed to answer "what does one request cost, and how long does
it take?" and to count errors. It deliberately stores **no prompt or output
text**, so parents' messages and health details never end up in this table.
"""

import enum
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Enum, Integer, Numeric, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class LlmPurpose(enum.StrEnum):
    intent_classify = "intent_classify"
    rx_extract = "rx_extract"
    chat_answer = "chat_answer"  # one step of the chat assistant's tool loop (S13)
    lab_extract = "lab_extract"  # reading one lab report photo (S14)


class LlmCallStatus(enum.StrEnum):
    ok = "ok"
    api_error = "api_error"  # the API returned an error after the SDK's retries
    timeout = "timeout"
    invalid_output = "invalid_output"  # the reply didn't match our schema
    refusal = "refusal"  # the model declined (stop_reason == "refusal")
    over_budget = "over_budget"  # not called at all: the day's budget was used up


class LlmCall(Base):
    __tablename__ = "llm_calls"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    purpose: Mapped[LlmPurpose] = mapped_column(Enum(LlmPurpose, name="llm_purpose"))
    model: Mapped[str] = mapped_column(String(60))
    prompt_version: Mapped[str] = mapped_column(String(20))
    status: Mapped[LlmCallStatus] = mapped_column(
        Enum(LlmCallStatus, name="llm_call_status"), index=True
    )
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    latency_ms: Mapped[int] = mapped_column(Integer)
    # Computed from tokens and the price table in app/services/llm_client.py.
    cost_usd: Mapped[Decimal] = mapped_column(Numeric(10, 6), default=Decimal("0"))
    # Short error class or reason, never message content.
    error: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # Anthropic's request id, useful when reporting a problem to them.
    request_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # The inbound message, prescription or lab report this call was about (no FK).
    related_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
