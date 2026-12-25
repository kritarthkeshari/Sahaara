"""The one place the app talks to Claude.

Every call goes through `LlmClient.parse()` (one question, one structured
answer) or `LlmClient.create()` (one step of a tool-use loop, for the chat
assistant). Both:
  1. stop here if today's calls have cost the daily budget,
  2. ask Claude for a reply that matches a schema (structured output),
  3. measure latency, read token usage and work out the cost,
  4. write one row to `llm_calls` (observability, requirement 8),
  5. never raise for API problems: they return `None` plus a record whose
     `status` says what went wrong, so callers can fall back safely.

Model: Claude Haiku 5.5 only (project decision; $5 total budget).
"""

import base64
import json
import logging
import os
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import TypeVar

import anthropic
import pydantic

from app.config import get_settings
from app.models.llm_call import LlmCall, LlmCallStatus, LlmPurpose
from app.services import limits

logger = logging.getLogger(__name__)

MODEL = "claude-haiku-5-5"

# USD per million tokens (input, output), for prompts of 100K tokens or fewer.
# Source: Anthropic's published Claude Haiku 5.5 pricing, as listed Nov 2026.
# Check the pricing page before quoting costs; update here if it changes.
PRICE_PER_MTOK: dict[str, tuple[Decimal, Decimal]] = {
    "claude-haiku-5-5": (Decimal("0.10"), Decimal("0.50")),
}

T = TypeVar("T", bound=pydantic.BaseModel)


@dataclass
class CallRecord:
    """What we know about one LLM call. Saved to `llm_calls`."""

    purpose: LlmPurpose
    model: str
    prompt_version: str
    status: LlmCallStatus
    latency_ms: int
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: Decimal = Decimal("0")
    error: str | None = None
    request_id: str | None = None


def cost_for(model: str, input_tokens: int, output_tokens: int) -> Decimal:
    price_in, price_out = PRICE_PER_MTOK[model]
    return (Decimal(input_tokens) * price_in + Decimal(output_tokens) * price_out) / Decimal(
        1_000_000
    )


class OverBudget(Exception):
    """Today's calls have cost the daily budget, so this one isn't made."""


def budget_used_up() -> bool:
    """A brake, not an exact limit: calls at the same moment can still go a little over.
    If the database can't tell, the answer is no: the app must not get worse because of a
    check on costs."""
    from app.db import SessionLocal  # imported here so unit tests need no database

    budget = get_settings().llm_daily_budget_usd
    if budget is None:
        return False
    try:
        with SessionLocal() as db:
            return limits.ai_cost_today(db, datetime.now(UTC)) >= Decimal(str(budget))
    except Exception as exc:  # noqa: BLE001
        logger.warning("could not check the daily budget: %s", type(exc).__name__)
        return False


def save_to_db(record: CallRecord, related_id=None) -> None:
    """Default recorder: insert one row into llm_calls.

    A logging failure must never break the feature itself, so errors here are
    logged and swallowed.
    """
    from app.db import SessionLocal  # imported here so unit tests need no database

    try:
        with SessionLocal() as db:
            db.add(LlmCall(**record.__dict__, related_id=related_id))
            db.commit()
    except Exception as exc:  # noqa: BLE001
        logger.warning("could not save llm_call record: %s", type(exc).__name__)


def build_content(user_text: str, image: tuple[bytes, str] | None) -> str | list[dict]:
    """Message content: plain text, or an image block followed by the text."""
    if image is None:
        return user_text
    data, media_type = image
    return [
        {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": media_type,
                "data": base64.standard_b64encode(data).decode("ascii"),
            },
        },
        {"type": "text", "text": user_text},
    ]


class LlmClient:
    def __init__(
        self,
        client: anthropic.Anthropic | None = None,
        recorder: Callable[..., None] = save_to_db,
        used_up: Callable[[], bool] = budget_used_up,
    ):
        # The Anthropic client reads ANTHROPIC_API_KEY from the environment.
        # It's created on first use, so importing this module needs no key.
        self._client = client
        self._recorder = recorder
        self._used_up = used_up

    def _get_client(self) -> anthropic.Anthropic:
        """The way to Claude: every call asks for it here, so none gets past the budget."""
        if self._used_up():
            raise OverBudget
        if self._client is None:
            if not os.environ.get("ANTHROPIC_API_KEY"):
                # With no key the SDK raises a plain TypeError in the middle of the call.
                # This is one of its own errors, so it is handled like any failed call.
                raise anthropic.AnthropicError("ANTHROPIC_API_KEY is not set")
            # The SDK retries rate limits and server errors itself (max_retries).
            self._client = anthropic.Anthropic(max_retries=2, timeout=30.0)
        return self._client

    def parse(
        self,
        *,
        purpose: LlmPurpose,
        prompt_version: str,
        system: str,
        user_text: str,
        output_model: type[T],
        max_tokens: int,
        effort: str = "low",
        related_id=None,
        image: tuple[bytes, str] | None = None,
    ) -> tuple[T | None, CallRecord]:
        """Ask Claude for a reply matching `output_model`.

        `image` is optional (bytes, media type such as "image/jpeg"); it's sent
        before the text, for example a prescription photo.

        Returns (parsed, record). `parsed` is None when anything went wrong;
        `record.status` says what.
        """
        start = time.perf_counter()
        parsed: T | None = None
        status = LlmCallStatus.ok
        error = None
        request_id = None
        input_tokens = output_tokens = 0

        try:
            response = self._get_client().messages.parse(
                model=MODEL,
                max_tokens=max_tokens,
                system=system,
                messages=[{"role": "user", "content": build_content(user_text, image)}],
                output_format=output_model,
                output_config={"effort": effort},
            )
            request_id = getattr(response, "_request_id", None)
            input_tokens = response.usage.input_tokens
            output_tokens = response.usage.output_tokens

            if response.stop_reason == "refusal":
                status, error = LlmCallStatus.refusal, "refusal"
            elif response.parsed_output is None:
                status, error = LlmCallStatus.invalid_output, f"stop_reason={response.stop_reason}"
            else:
                parsed = response.parsed_output
        except OverBudget:
            status, error = LlmCallStatus.over_budget, "daily budget used up"
        except anthropic.APITimeoutError:
            status, error = LlmCallStatus.timeout, "APITimeoutError"
        except anthropic.APIStatusError as exc:
            status, error = LlmCallStatus.api_error, f"{type(exc).__name__} {exc.status_code}"
        except anthropic.APIConnectionError:
            status, error = LlmCallStatus.api_error, "APIConnectionError"
        except (pydantic.ValidationError, ValueError) as exc:
            status, error = LlmCallStatus.invalid_output, type(exc).__name__
        except anthropic.AnthropicError as exc:
            # Anything else from the SDK (for example missing credentials):
            # still fail safe instead of crashing the caller.
            status, error = LlmCallStatus.api_error, type(exc).__name__

        record = self._record(purpose, prompt_version, start, status, input_tokens,
                              output_tokens, error, request_id, related_id)
        return parsed, record

    def create(
        self,
        *,
        purpose: LlmPurpose,
        prompt_version: str,
        system: str,
        messages: list[dict],
        tools: list[dict],
        output_schema: dict,
        max_tokens: int,
        effort: str = "low",
        related_id=None,
    ) -> tuple[object | None, CallRecord]:
        """One request of a tool-use conversation; the caller runs the loop.

        Claude either asks for tools (stop_reason "tool_use") or gives its final
        answer as JSON matching `output_schema` (stop_reason "end_turn").
        Thinking is left at the model's default (adaptive), which the docs advise
        when tools and a JSON output format are used together.

        Returns (response, record). `response` is the SDK's Message, or None when
        anything went wrong (API error, refusal, cut off, not valid JSON);
        `record.status` says what.
        """
        start = time.perf_counter()
        response = None
        status = LlmCallStatus.ok
        error = None
        request_id = None
        input_tokens = output_tokens = 0

        try:
            response = self._get_client().messages.create(
                model=MODEL,
                max_tokens=max_tokens,
                system=system,
                messages=messages,
                tools=tools,
                output_config={"effort": effort,
                               "format": {"type": "json_schema", "schema": output_schema}},
            )
            request_id = getattr(response, "_request_id", None)
            input_tokens = response.usage.input_tokens
            output_tokens = response.usage.output_tokens

            if response.stop_reason == "refusal":
                status, error = LlmCallStatus.refusal, "refusal"
            elif response.stop_reason == "end_turn":
                text = next((b.text for b in response.content if b.type == "text"), "")
                json.loads(text)  # the format should guarantee it; check anyway
            elif response.stop_reason != "tool_use":
                status, error = LlmCallStatus.invalid_output, f"stop_reason={response.stop_reason}"
        except OverBudget:
            status, error = LlmCallStatus.over_budget, "daily budget used up"
        except anthropic.APITimeoutError:
            status, error = LlmCallStatus.timeout, "APITimeoutError"
        except anthropic.APIStatusError as exc:
            status, error = LlmCallStatus.api_error, f"{type(exc).__name__} {exc.status_code}"
        except anthropic.APIConnectionError:
            status, error = LlmCallStatus.api_error, "APIConnectionError"
        except ValueError as exc:  # json.JSONDecodeError is a ValueError
            status, error = LlmCallStatus.invalid_output, type(exc).__name__
        except anthropic.AnthropicError as exc:
            status, error = LlmCallStatus.api_error, type(exc).__name__

        record = self._record(purpose, prompt_version, start, status, input_tokens,
                              output_tokens, error, request_id, related_id)
        return (response if status is LlmCallStatus.ok else None), record

    def _record(self, purpose, prompt_version, start, status, input_tokens, output_tokens,
                error, request_id, related_id) -> CallRecord:
        """Build the call's record, log a failure, and save it (llm_calls)."""
        record = CallRecord(
            purpose=purpose,
            model=MODEL,
            prompt_version=prompt_version,
            status=status,
            latency_ms=round((time.perf_counter() - start) * 1000),
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost_for(MODEL, input_tokens, output_tokens),
            error=error,
            request_id=request_id,
        )
        if status is not LlmCallStatus.ok:
            logger.warning("no answer from the AI: purpose=%s status=%s error=%s",
                           purpose, status, error)
        self._recorder(record, related_id)
        return record
