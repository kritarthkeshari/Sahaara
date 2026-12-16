"""v2 intent parser and LLM client, with Claude mocked out.

No real API calls and no cost: a fake Anthropic client returns whatever each
test needs. This is what CI runs. The real model is measured by the eval
(evals/run.py --version v2), run by hand.
"""

from decimal import Decimal
from types import SimpleNamespace

import anthropic
import httpx2
import pytest

from app.models.llm_call import LlmCallStatus
from app.services.intent_parser import IntentOutput, classify
from app.services.llm_client import LlmClient, cost_for


class FakeMessages:
    def __init__(self, result=None, error=None):
        self.result, self.error, self.calls = result, error, 0

    def parse(self, **kwargs):
        self.calls += 1
        if self.error:
            raise self.error
        return self.result


def fake_response(intent="taken", confidence=0.95, stop_reason="end_turn", parsed=True):
    return SimpleNamespace(
        parsed_output=IntentOutput(intent=intent, confidence=confidence) if parsed else None,
        stop_reason=stop_reason,
        usage=SimpleNamespace(input_tokens=400, output_tokens=60),
        _request_id="req_test",
    )


def make_llm(result=None, error=None):
    messages = FakeMessages(result, error)
    records = []
    llm = LlmClient(
        client=SimpleNamespace(messages=messages),
        recorder=lambda record, related_id=None: records.append(record),
    )
    return llm, messages, records


def test_emergency_skips_the_llm_entirely():
    llm, messages, records = make_llm(fake_response("taken"))

    result = classify("chakkar aa raha hai", llm=llm)

    assert result.intent == "help"
    assert result.source == "safety_net"
    assert messages.calls == 0  # no API call, no cost, no dependency on the LLM
    assert records == []


def test_confident_llm_answer_is_used_and_logged():
    llm, _, records = make_llm(fake_response("not_yet", 0.9))

    result = classify("thodi der baad", llm=llm)

    assert result.intent == "not_yet"
    assert result.source == "llm"
    assert len(records) == 1
    assert records[0].status == LlmCallStatus.ok
    assert records[0].input_tokens == 400 and records[0].output_tokens == 60


def test_low_confidence_becomes_unknown():
    llm, _, _ = make_llm(fake_response("taken", 0.55))

    result = classify("hmm theek", llm=llm)

    assert result.intent == "unknown"
    assert result.source == "llm_low_confidence"
    assert result.llm_intent == "taken"


def test_api_error_fails_safe_to_unknown():
    request = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    error = anthropic.InternalServerError(
        "boom", response=httpx2.Response(500, request=request), body=None
    )
    llm, _, records = make_llm(error=error)

    result = classify("le li", llm=llm)

    assert result.intent == "unknown"
    assert result.source == "llm_failed"
    assert records[0].status == LlmCallStatus.api_error


def test_refusal_fails_safe_to_unknown():
    llm, _, records = make_llm(fake_response(stop_reason="refusal", parsed=False))

    result = classify("le li", llm=llm)

    assert result.intent == "unknown"
    assert records[0].status == LlmCallStatus.refusal


@pytest.mark.parametrize("confidence, expected", [(1.7, 1.0), (-0.2, 0.0)])
def test_confidence_is_clamped(confidence, expected):
    llm, _, _ = make_llm(fake_response("taken", confidence))
    result = classify("ho gaya", llm=llm)
    assert result.confidence == expected


def test_cost_uses_the_price_table():
    # 1M input tokens at $0.10 plus 1M output tokens at $0.50
    assert cost_for("claude-haiku-5-5", 1_000_000, 1_000_000) == Decimal("0.60")
