"""Lab report extraction service (lab_v1), with Claude mocked out."""

import base64
from types import SimpleNamespace

import pydantic
import pytest

from app.models.llm_call import LlmCallStatus, LlmPurpose
from app.services.lab_extraction import (
    SYSTEM_PROMPT,
    ExtractedResult,
    LabExtraction,
    extract,
    tidy,
    valid_date,
)
from app.services.lab_tests import TEST_KEYS
from app.services.llm_client import LlmClient


def result(**overrides):
    values = {"test": "hba1c", "name_on_report": "HbA1c", "value": 7.2, "unit": "%",
              "ref_low": 4.0, "ref_high": 5.6, "confidence": 0.9}
    return ExtractedResult(**{**values, **overrides})


def reading(**overrides):
    values = {"is_lab_report": True, "collected_on": "2026-11-05", "results": [result()],
              "other_tests": ["Estimated Average Glucose (eAG)"], "unreadable_parts": []}
    return LabExtraction(**{**values, **overrides})


class FakeMessages:
    def __init__(self, parsed):
        self.parsed, self.kwargs = parsed, None

    def parse(self, **kwargs):
        self.kwargs = kwargs
        return SimpleNamespace(parsed_output=self.parsed,
                               stop_reason="end_turn" if self.parsed else "max_tokens",
                               usage=SimpleNamespace(input_tokens=1800, output_tokens=600),
                               _request_id="req_lab")


def fake_llm(parsed):
    messages = FakeMessages(parsed)
    records = []
    llm = LlmClient(client=SimpleNamespace(messages=messages),
                    recorder=lambda record, related_id=None: records.append(record))
    return llm, messages, records


def test_sends_the_image_first_then_the_instruction():
    llm, messages, _ = fake_llm(reading())

    extract(b"\xff\xd8fake-jpeg", "image/jpeg", llm=llm)

    content = messages.kwargs["messages"][0]["content"]
    assert content[0]["type"] == "image"
    assert content[0]["source"]["data"] == base64.standard_b64encode(
        b"\xff\xd8fake-jpeg").decode("ascii")
    assert content[1]["type"] == "text"
    assert messages.kwargs["output_format"] is LabExtraction
    assert messages.kwargs["output_config"] == {"effort": "medium"}


def test_successful_extraction_is_logged_as_lab_extract():
    llm, _, records = fake_llm(reading())

    parsed, call = extract(b"img", "image/jpeg", llm=llm)

    assert parsed.results[0].test == "hba1c"
    assert call.status == LlmCallStatus.ok
    assert records[0].purpose == LlmPurpose.lab_extract
    assert records[0].prompt_version == "lab_v1"


def test_failed_extraction_returns_none():
    llm, _, records = fake_llm(None)

    parsed, call = extract(b"img", "image/jpeg", llm=llm)

    assert parsed is None
    assert call.status == LlmCallStatus.invalid_output
    assert len(records) == 1  # the failed call is still logged


def test_confidence_is_kept_within_zero_and_one():
    tidied = tidy(reading(results=[result(confidence=1.7), result(test="tsh", confidence=-0.2)]))

    assert [r.confidence for r in tidied.results] == [1.0, 0.0]


def test_values_from_a_page_that_isnt_a_lab_report_are_dropped():
    # The prompt asks for no results, and the code makes sure.
    tidied = tidy(reading(is_lab_report=False, results=[result(test="glucose_random", value=222,
                                                               unit="mg/dL")]))

    assert tidied.results == []


@pytest.mark.parametrize(("given", "kept"), [
    ("2026-11-05", "2026-11-05"),
    ("2026-02-30", None),  # no such day
    ("05/11/2026", None),  # not the asked-for format: the earner types it in
    (None, None),
])
def test_only_a_real_date_is_kept(given, kept):
    assert valid_date(given) == kept
    assert tidy(reading(collected_on=given)).collected_on == kept


def test_the_schema_accepts_only_tracked_tests():
    with pytest.raises(pydantic.ValidationError):
        result(test="estimated_average_glucose")


def test_a_value_printed_as_a_limit_can_be_null():
    assert result(test="vitamin_d", value=None, unit="ng/mL").value is None


def test_the_prompt_names_every_tracked_test():
    for key in TEST_KEYS:
        assert f"- {key}: " in SYSTEM_PROMPT, key
