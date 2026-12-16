"""The E1 prescription dataset and its generator (evals/datasets/rx/generate.py)."""

import json
from collections import Counter

import pytest

import evals.run as runner
from app.services.rx_extraction import ExtractedMedicine
from evals.datasets.rx import generate as gen

RX_DIR = runner.EVALS_DIR / "datasets" / "rx"


@pytest.fixture(scope="module")
def cases():
    return runner.load_cases("rx")


def test_dataset_is_large_enough_and_synthetic(cases):
    assert len(cases) >= 50
    assert len({c["id"] for c in cases}) == len(cases)
    for c in cases:
        assert "source:synthetic" in c["tags"]
        assert (RX_DIR / c["image"]).is_file()


def test_every_messy_feature_from_scope_is_covered(cases):
    tags = Counter(t for c in cases for t in c["tags"])
    for feature in ["handwritten", "printed", "phone_photo", "low_quality", "hindi",
                    "as_needed", "weekly", "topical", "half_tab", "missing_timing",
                    "crossed_out", "pharmacy_bill", "two_patients"]:
        assert tags[feature] >= 3, feature


def test_gold_labels_fit_the_extraction_schema(cases):
    # If a gold label couldn't be produced by the model's schema, the eval
    # would be unfair. Every gold medicine must validate against it.
    for c in cases:
        for m in c["gold"]["medicines"]:
            ExtractedMedicine(**m, confidence=1.0)


def test_gold_labels_follow_the_dataset_rules(cases):
    for c in cases:
        for m in c["gold"]["medicines"]:
            if m["frequency"] == "as_needed":
                assert m["timings"] == []  # SOS medicines get no reminders
            if m["frequency"] == "weekly":
                assert len(m["days_of_week"]) == 1
            if "pharmacy_bill" in c["tags"]:
                assert m["frequency"] is None and m["units_per_dose"] is None
        assert c["gold"]["multiple_patients"] == ("two_patients" in c["tags"])


def test_generator_is_deterministic(tmp_path):
    first, second = tmp_path / "a", tmp_path / "b"
    gen.generate(first, n=4)
    gen.generate(second, n=4)

    assert (first / "cases.jsonl").read_text() == (second / "cases.jsonl").read_text()
    for name in ["rx-001.jpg", "rx-004.jpg"]:
        assert (first / "images" / name).read_bytes() == (second / "images" / name).read_bytes()


def test_committed_labels_match_the_generator(tmp_path):
    # The committed cases.jsonl is exactly what the generator produces, so the
    # labels weren't edited by hand after generation.
    gen.generate(tmp_path)
    fresh = (tmp_path / "cases.jsonl").read_text(encoding="utf8")
    committed = (RX_DIR / "cases.jsonl").read_text(encoding="utf8")
    assert [json.loads(line) for line in fresh.splitlines()] == [
        json.loads(line) for line in committed.splitlines()]


def test_dose_pattern_uses_the_1_0_1_notation():
    assert gen.dose_pattern(1, ["morning", "night"]) == "1-0-1"
    assert gen.dose_pattern(0.5, ["morning"]) == "½-0-0"


def test_long_lines_are_wrapped_to_fit_the_page():
    text = "   ".join(["1. Tab. Methylcobalamin 1500 mcg", "0-1-0", "x 2 weeks",
                       "khane ke baad", "continue as before"])
    lines = gen.wrap(text, 24, True, 400)

    assert len(lines) > 1
    assert "   ".join(lines) == text  # nothing dropped
