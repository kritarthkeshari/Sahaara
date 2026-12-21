"""The E6 lab report dataset and its generator (evals/datasets/lab/generate.py)."""

import json
import random
from collections import Counter
from datetime import date

import pytest
from PIL import Image, ImageDraw

import evals.run as runner
from app.services.lab_extraction import LabExtraction
from app.services.lab_tests import TESTS, is_chart_unit, is_impossible
from evals.datasets.lab import generate as gen

LAB_DIR = runner.EVALS_DIR / "datasets" / "lab"


@pytest.fixture(scope="module")
def cases():
    return runner.load_cases("lab")


def test_dataset_is_large_enough_and_synthetic(cases):
    assert len(cases) >= 50
    assert len({c["id"] for c in cases}) == len(cases)
    for c in cases:
        assert "source:synthetic" in c["tags"]
        assert (LAB_DIR / c["image"]).is_file()


def test_every_messy_feature_from_scope_is_covered(cases):
    tags = Counter(t for c in cases for t in c["tags"])
    for feature in ["pathlab", "diagnostic", "hospital", "phone_photo", "low_quality", "scan",
                    "tiered_range", "trap:eag", "trap:bun", "trap:urine_sugar", "trap:t3_t4",
                    "trap:lipid_calculated", "panel:random_sugar", "mmol", "censored",
                    "report_date_only", "day_le_12", "hindi", "handwritten_note",
                    "not_lab_report"]:
        assert tags[feature] >= 3, feature
    assert tags["trap:ifcc"] >= 1
    assert tags["no_tracked_tests"] >= 1


def test_every_tracked_test_appears(cases):
    seen = {r["test"] for c in cases for r in c["gold"]["results"]}
    assert seen == set(TESTS)


def test_gold_labels_follow_the_dataset_rules(cases):
    for c in cases:
        gold = c["gold"]
        keys = [r["test"] for r in gold["results"]]
        assert len(keys) == len(set(keys)), c["id"]  # each test at most once per report
        if not gold["is_lab_report"]:
            assert gold["results"] == [] and gold["collected_on"] is None
        if "report_date_only" in c["tags"]:
            assert gold["collected_on"] is None
        elif gold["is_lab_report"]:
            assert date.fromisoformat(gold["collected_on"]) <= date(2026, 12, 15)
        # Only a value printed as a limit ("< 3.0") has no number.
        nulls = [r for r in gold["results"] if r["value"] is None]
        assert len(nulls) == ("censored" in c["tags"]), c["id"]
        for r in gold["results"]:
            assert r["unit"], c["id"]
            if r["ref_low"] is not None and r["ref_high"] is not None:
                assert r["ref_low"] <= r["ref_high"]
            # The app's "impossible value" check must never fire on a real value.
            assert not is_impossible(r["test"], r["value"], r["unit"]), c["id"]
            # Only the mmol/L cases print a unit the app doesn't chart.
            if not is_chart_unit(r["test"], r["unit"]):
                assert "mmol" in c["tags"] and r["unit"] == "mmol/L", c["id"]


def test_gold_labels_fit_the_extraction_schema(cases):
    # A perfect reading of every report is a valid model output: the schema can
    # say everything the labels say (each test key, a null value, a null date).
    for c in cases:
        gold = c["gold"]
        LabExtraction(is_lab_report=gold["is_lab_report"], collected_on=gold["collected_on"],
                      results=[{**r, "name_on_report": r["test"], "confidence": 1.0}
                               for r in gold["results"]],
                      other_tests=gold["untracked"], unreadable_parts=[])


def test_generator_is_deterministic(tmp_path):
    first, second = tmp_path / "a", tmp_path / "b"
    gen.generate(first, n=4)
    gen.generate(second, n=4)

    assert (first / "cases.jsonl").read_text() == (second / "cases.jsonl").read_text()
    for name in ["lab-001.jpg", "lab-004.jpg"]:
        assert (first / "images" / name).read_bytes() == (second / "images" / name).read_bytes()


def test_committed_labels_match_the_generator(tmp_path):
    # The committed cases.jsonl is exactly what the generator produces, so the
    # labels weren't edited by hand after generation.
    gen.generate(tmp_path)
    fresh = (tmp_path / "cases.jsonl").read_text(encoding="utf8")
    committed = (LAB_DIR / "cases.jsonl").read_text(encoding="utf8")
    assert [json.loads(line) for line in fresh.splitlines()] == [
        json.loads(line) for line in committed.splitlines()]


def test_printed_ranges_match_their_limits():
    assert gen.printed_range("70", "100") == ["70 - 100"]
    assert gen.printed_range(None, "200") == ["< 200"]
    assert gen.printed_range("40", None) == ["> 40"]


def test_flags_follow_the_printed_range():
    def fasting(value):
        return gen.Row("FBS", str(value), "mg/dL", ["70 - 100"], "glucose_fasting", value,
                       70.0, 100.0)

    assert fasting(126.0).flag == "H"
    assert fasting(65.0).flag == "L"
    assert fasting(100.0).flag == ""
    assert fasting(None).flag == ""  # a value printed as a limit gets no flag


def test_dates_are_printed_day_first():
    day = date(2026, 11, 5)
    assert gen.date_text(day, "slash") == "05/11/2026"
    assert gen.date_text(day, "dash") == "05-11-2026"
    assert gen.date_text(day, "mon") == "05-Nov-2026"


def test_ldl_is_calculated_from_the_other_lipids():
    _, rows = gen.lipid_panel(random.Random(1), gen.Style(sex="F"), extras=False)
    tc, tg, hdl, ldl = (r.value for r in rows)
    assert abs(ldl - (tc - hdl - tg / 5)) <= 0.5  # printed rounded to a whole number


def test_a_value_printed_as_a_limit_has_no_gold_number():
    row = gen.tracked_row("vitamin_d", random.Random(3), gen.Style(sex="F", censored="vitamin_d"))
    assert row.value is None
    assert row.result.startswith(("<", ">"))


def test_mmol_sugar_is_printed_in_mmol_and_not_converted():
    row = gen.tracked_row("glucose_fasting", random.Random(3),
                          gen.Style(sex="M", mmol="glucose_fasting"))
    assert row.unit == "mmol/L"
    assert row.value == float(row.result) < 30  # a mmol/L number, as printed


def test_text_that_would_run_off_its_column_is_refused():
    d = ImageDraw.Draw(Image.new("RGBA", (gen.PAGE_W, gen.PAGE_H)))
    with pytest.raises(ValueError):
        gen.put(d, (gen.PAGE_W - 60, 10), "Glycosylated Haemoglobin (HbA1c)", 16)
