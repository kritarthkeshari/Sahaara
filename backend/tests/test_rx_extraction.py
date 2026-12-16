"""Prescription extraction service (rx_v1), with Claude mocked out."""

import base64
from types import SimpleNamespace

import pydantic
import pytest

from app.models.llm_call import LlmCallStatus, LlmPurpose
from app.services.llm_client import LlmClient, build_content
from app.services.rx_extraction import (
    CONFIDENCE_THRESHOLD,
    ExtractedMedicine,
    RxExtraction,
    extract,
    needs_review,
)


def medicine(**overrides):
    values = {"name": "Amlodipine", "strength": "5 mg", "form": "tablet",
              "units_per_dose": 1, "frequency": "daily", "timings": ["morning"],
              "days_of_week": [], "duration_days": 30, "instructions": None,
              "confidence": 0.9}
    return ExtractedMedicine(**{**values, **overrides})


class FakeMessages:
    def __init__(self, parsed):
        self.parsed, self.kwargs = parsed, None

    def parse(self, **kwargs):
        self.kwargs = kwargs
        return SimpleNamespace(parsed_output=self.parsed,
                               stop_reason="end_turn" if self.parsed else "max_tokens",
                               usage=SimpleNamespace(input_tokens=1500, output_tokens=400),
                               _request_id="req_rx")


def fake_llm(parsed):
    messages = FakeMessages(parsed)
    records = []
    llm = LlmClient(client=SimpleNamespace(messages=messages),
                    recorder=lambda record, related_id=None: records.append(record))
    return llm, messages, records


def test_sends_the_image_first_then_the_instruction():
    llm, messages, _ = fake_llm(RxExtraction(medicines=[medicine()], multiple_patients=False,
                                             unreadable_parts=[]))

    extract(b"\xff\xd8fake-jpeg", "image/jpeg", llm=llm)

    content = messages.kwargs["messages"][0]["content"]
    assert content[0]["type"] == "image"
    assert content[0]["source"] == {"type": "base64", "media_type": "image/jpeg",
                                    "data": base64.standard_b64encode(b"\xff\xd8fake-jpeg")
                                    .decode("ascii")}
    assert content[1]["type"] == "text"
    assert messages.kwargs["output_format"] is RxExtraction
    assert messages.kwargs["output_config"] == {"effort": "medium"}


def test_successful_extraction_is_logged_as_rx_extract():
    llm, _, records = fake_llm(RxExtraction(medicines=[medicine()], multiple_patients=False,
                                            unreadable_parts=[]))

    result, call = extract(b"img", "image/jpeg", llm=llm)

    assert result.medicines[0].name == "Amlodipine"
    assert call.status == LlmCallStatus.ok
    assert records[0].purpose == LlmPurpose.rx_extract
    assert records[0].prompt_version == "rx_v1"


def test_failed_extraction_returns_none():
    llm, _, records = fake_llm(None)

    result, call = extract(b"img", "image/jpeg", llm=llm)

    assert result is None
    assert call.status == LlmCallStatus.invalid_output
    assert len(records) == 1


def test_confidence_is_clamped_to_0_1():
    llm, _, _ = fake_llm(RxExtraction(
        medicines=[medicine(confidence=1.4), medicine(name="Metformin", confidence=-0.1)],
        multiple_patients=False, unreadable_parts=[]))

    result, _ = extract(b"img", "image/jpeg", llm=llm)

    assert [m.confidence for m in result.medicines] == [1.0, 0.0]


def test_low_confidence_medicines_need_review():
    assert needs_review(medicine(confidence=CONFIDENCE_THRESHOLD - 0.01))
    assert not needs_review(medicine(confidence=CONFIDENCE_THRESHOLD))


def test_schema_rejects_values_outside_the_allowed_lists():
    with pytest.raises(pydantic.ValidationError):
        medicine(timings=["evening"])  # only morning / afternoon / night
    with pytest.raises(pydantic.ValidationError):
        medicine(frequency="sometimes")


def test_text_only_content_stays_a_plain_string():
    assert build_content("hello", None) == "hello"
