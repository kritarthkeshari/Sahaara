"""The tracked lab tests and their rules (app/services/lab_tests.py)."""

from typing import get_args

import pytest

from app.services import lab_tests
from app.services.lab_tests import (
    TEST_KEYS,
    TESTS,
    is_chart_unit,
    is_impossible,
    needs_review,
    normalise_unit,
    range_position,
    review_flags,
)


def test_the_schema_type_lists_exactly_the_tracked_tests():
    # The AI's output schema and the approval request use TestKey; the charts
    # and checks use TESTS. They must never drift apart.
    assert list(get_args(lab_tests.TestKey)) == TEST_KEYS
    assert len(TEST_KEYS) == 17


def test_every_test_is_well_formed():
    for key, test in TESTS.items():
        assert test.key == key
        assert test.name and test.unit
        assert test.low_possible < test.high_possible
        # The unit the app shows is one of the spellings it accepts.
        assert normalise_unit(test.unit) in test.unit_spellings, key


@pytest.mark.parametrize(("printed", "normalised"), [
    ("mg/dL", "mg/dl"),
    ("mg / dl", "mg/dl"),
    ("µIU/mL", "uiu/ml"),  # micro sign
    ("μIU/ml", "uiu/ml"),  # Greek mu, which looks the same
    ("gm%", "gm%"),
    ("mEq/L.", "meq/l"),
    (None, ""),
])
def test_unit_spellings_are_normalised_for_comparison(printed, normalised):
    assert normalise_unit(printed) == normalised


def test_chart_units_accept_other_spellings_of_the_same_unit():
    assert is_chart_unit("glucose_fasting", "mg/dl")
    assert is_chart_unit("tsh", "mIU/L")  # numerically the same as µIU/mL
    assert is_chart_unit("hemoglobin", "gm%")
    assert is_chart_unit("sodium", "mEq/L")


def test_other_units_are_not_chart_units():
    # Sugar in mmol/L is a different number: it is listed, never charted.
    assert not is_chart_unit("glucose_fasting", "mmol/L")
    assert not is_chart_unit("hba1c", "mmol/mol")
    assert not is_chart_unit("creatinine", None)


def test_impossible_values_catch_misreadings():
    # A fasting sugar of 6.1 mg/dL is what 6.1 mmol/L read as mg/dL looks like.
    assert is_impossible("glucose_fasting", 6.1, "mg/dL")
    # Creatinine in µmol/L (88) read as mg/dL.
    assert is_impossible("creatinine", 88, "mg/dL")
    # Haemoglobin in g/L (128) read as g/dL.
    assert is_impossible("hemoglobin", 128, "g/dL")


def test_real_values_are_never_impossible():
    assert not is_impossible("glucose_fasting", 126, "mg/dL")
    assert not is_impossible("hba1c", 7.2, "%")
    assert not is_impossible("tsh", 0.01, "µIU/mL")
    assert not is_impossible("triglycerides", 1200, "mg/dL")  # very high, but real


def test_values_in_another_unit_or_missing_are_not_checked():
    assert not is_impossible("glucose_fasting", 6.1, "mmol/L")  # not charted, not checked
    assert not is_impossible("glucose_fasting", None, "mg/dL")


@pytest.mark.parametrize(("value", "low", "high", "position"), [
    (90, 70, 100, "within"),
    (100, 70, 100, "within"),  # the limits themselves are within
    (65, 70, 100, "below"),
    (126, 70, 100, "above"),
    (230, None, 200, "above"),  # "< 200"
    (35, 40, None, "below"),  # "> 40"
    (5.0, None, None, "no_range"),
])
def test_range_position_against_the_labs_own_range(value, low, high, position):
    assert range_position(value, low, high) == position


def test_review_flag_marks_unsure_or_impossible_values():
    assert needs_review("hba1c", 7.2, "%", confidence=0.5)  # the model was unsure
    assert needs_review("glucose_fasting", 6.1, "mg/dL", confidence=0.95)  # impossible
    assert not needs_review("hba1c", 7.2, "%", confidence=0.95)
    assert not needs_review("hba1c", 7.2, "%", confidence=0.70)  # the threshold itself is sure
    # A value with no number is not flagged by this rule: the review screen
    # can't approve it until the earner types the number in.
    assert not needs_review("vitamin_d", None, "ng/mL", confidence=0.95)


def reading(test, value, unit, confidence=0.95):
    return {"test": test, "value": value, "unit": unit, "confidence": confidence}


def test_review_flags_also_mark_a_test_read_twice():
    flags = review_flags([reading("urea", 29.8, "mg/dL"), reading("urea", 13.9, "mg/dL"),
                          reading("hba1c", 7.2, "%")])
    assert flags == [True, True, False]  # both copies of urea; HbA1c is fine
    assert review_flags([reading("tsh", 2.1, "mIU/L", confidence=0.4)]) == [True]
    assert review_flags([]) == []
