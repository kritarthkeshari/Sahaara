"""LLM client: the request it sends, every failure path, and the llm_calls row.

Claude is never really called here: a fake client stands in for the SDK.
"""

import logging
from decimal import Decimal
from types import SimpleNamespace

import anthropic
import httpx2
import pydantic
import pytest
from sqlalchemy import inspect, select

from app.models.llm_call import LlmCall, LlmCallStatus, LlmPurpose
from app.services.llm_client import MODEL, CallRecord, LlmClient, cost_for, save_to_db

REQUEST = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


class Answer(pydantic.BaseModel):
    value: str


class FakeMessages:
    def __init__(self, result=None, error=None):
        self.result, self.error, self.kwargs = result, error, None

    def parse(self, **kwargs):
        self.kwargs = kwargs
        if self.error:
            raise self.error
        return self.result


def response(parsed=True, stop_reason="end_turn"):
    return SimpleNamespace(
        parsed_output=Answer(value="x") if parsed else None,
        stop_reason=stop_reason,
        usage=SimpleNamespace(input_tokens=880, output_tokens=21),
        _request_id="req_123",
    )


def call(result=None, error=None, user_text="secret reply text"):
    messages = FakeMessages(result, error)
    records = []
    client = LlmClient(
        client=SimpleNamespace(messages=messages),
        recorder=lambda record, related_id=None: records.append((record, related_id)),
    )
    parsed, record = client.parse(
        purpose=LlmPurpose.intent_classify,
        prompt_version="test_v1",
        system="system prompt",
        user_text=user_text,
        output_model=Answer,
        max_tokens=256,
        effort="low",
        related_id="rel-1",
    )
    return parsed, record, messages, records


def test_sends_haiku_with_schema_and_effort():
    _, _, messages, _ = call(response())

    assert messages.kwargs["model"] == "claude-haiku-5-5" == MODEL
    assert messages.kwargs["output_format"] is Answer
    assert messages.kwargs["output_config"] == {"effort": "low"}
    assert messages.kwargs["system"] == "system prompt"
    assert messages.kwargs["max_tokens"] == 256


def test_success_returns_parsed_output_and_full_record():
    parsed, record, _, records = call(response())

    assert parsed == Answer(value="x")
    assert record.status == LlmCallStatus.ok
    assert (record.input_tokens, record.output_tokens) == (880, 21)
    assert record.cost_usd == cost_for(MODEL, 880, 21)
    assert record.request_id == "req_123"
    assert record.latency_ms >= 0
    assert records == [(record, "rel-1")]  # recorded exactly once, with the related id


@pytest.mark.parametrize(
    "error, status, error_text",
    [
        (anthropic.APITimeoutError(request=REQUEST), LlmCallStatus.timeout, "APITimeoutError"),
        (anthropic.APIConnectionError(request=REQUEST), LlmCallStatus.api_error,
         "APIConnectionError"),
        (anthropic.RateLimitError("slow down", response=httpx2.Response(429, request=REQUEST),
                                  body=None), LlmCallStatus.api_error, "RateLimitError 429"),
        (anthropic.AnthropicError("no credentials"), LlmCallStatus.api_error, "AnthropicError"),
    ],
)
def test_api_failures_return_none_and_are_recorded(error, status, error_text):
    parsed, record, _, records = call(error=error)

    assert parsed is None
    assert record.status == status
    assert record.error == error_text
    assert record.cost_usd == Decimal("0")
    assert len(records) == 1  # failures are logged too: they feed the error count


def test_missing_parsed_output_is_invalid_output():
    parsed, record, _, _ = call(response(parsed=False, stop_reason="max_tokens"))

    assert parsed is None
    assert record.status == LlmCallStatus.invalid_output
    assert record.error == "stop_reason=max_tokens"


def test_refusal_is_recorded_as_refusal():
    parsed, record, _, _ = call(response(parsed=False, stop_reason="refusal"))

    assert parsed is None
    assert record.status == LlmCallStatus.refusal


def test_failure_log_never_contains_the_message_text(caplog):
    with caplog.at_level(logging.WARNING):
        call(error=anthropic.APIConnectionError(request=REQUEST), user_text="mera BP high hai")

    assert "llm call failed" in caplog.text
    assert "mera BP high hai" not in caplog.text


def test_cost_matches_the_price_table():
    # 880 input tokens at $0.10/M + 21 output tokens at $0.50/M
    assert cost_for(MODEL, 880, 21) == Decimal("0.0000985")


def test_save_to_db_writes_one_llm_calls_row(db_session):
    record = CallRecord(
        purpose=LlmPurpose.intent_classify, model=MODEL, prompt_version="test_v1",
        status=LlmCallStatus.ok, latency_ms=812, input_tokens=880, output_tokens=21,
        cost_usd=Decimal("0.0000985"), request_id="req_123",
    )

    save_to_db(record)

    rows = db_session.scalars(select(LlmCall).where(LlmCall.prompt_version == "test_v1")).all()
    assert len(rows) == 1
    row = rows[0]
    assert row.status == LlmCallStatus.ok
    assert (row.input_tokens, row.output_tokens, row.latency_ms) == (880, 21, 812)
    assert row.cost_usd == Decimal("0.000099")  # stored with 6 decimal places
    assert row.created_at is not None


def test_llm_calls_table_has_no_column_for_message_text():
    # Privacy rule: prompts and replies are never stored.
    columns = {c.key for c in inspect(LlmCall).columns}
    assert not columns & {"prompt", "system", "user_text", "output", "response", "text"}


def test_save_to_db_never_breaks_the_caller(monkeypatch, caplog):
    def broken_session():
        raise RuntimeError("database is down")

    monkeypatch.setattr("app.db.SessionLocal", broken_session)
    record = CallRecord(
        purpose=LlmPurpose.intent_classify, model=MODEL, prompt_version="test_v1",
        status=LlmCallStatus.ok, latency_ms=1,
    )

    with caplog.at_level(logging.WARNING):
        save_to_db(record)  # must not raise

    assert "could not save llm_call record" in caplog.text
