"""E1 scoring (evals/rx_scoring.py) on small hand-worked prescriptions.

These pin down the rules in SCOPE section 8, above all what counts as a
*critical* error: a mistake that would send the parent a wrong reminder.
"""

import pytest

from evals import rx_scoring as rx


def med(name="Amlodipine", strength="5 mg", form="tablet", units=1, frequency="daily",
        timings=("morning",), days=(), duration=30, confidence=None):
    m = {"name": name, "strength": strength, "form": form, "units_per_dose": units,
         "frequency": frequency, "timings": list(timings), "days_of_week": list(days),
         "duration_days": duration, "instructions": None}
    if confidence is not None:
        m["confidence"] = confidence
    return m


def gold(*meds, multiple_patients=False):
    return {"medicines": list(meds), "multiple_patients": multiple_patients}


def pred(*meds, multiple_patients=False):
    return {"medicines": list(meds), "multiple_patients": multiple_patients,
            "unreadable_parts": []}


def test_perfect_read_is_fully_correct_with_no_critical_errors():
    result = rx.score_case(gold(med()), pred(med(confidence=0.9)))

    assert result["matched"] == 1
    assert result["fully_correct"] is True
    assert result["critical"] == []


@pytest.mark.parametrize("written, read", [
    ("Amlodipine", "Tab. Amlodipine"),
    ("Calcium + Vitamin D3", "Calcium carbonate + Vitamin D3"),
    ("Methylcobalamin", "Methylcobalamine"),  # small spelling slip
])
def test_names_match_despite_prefixes_and_small_differences(written, read):
    assert rx.name_similarity(written, read) >= 0.8


def test_different_medicines_do_not_match():
    assert rx.name_similarity("Amlodipine", "Atorvastatin") < 0.8


def test_strength_format_differences_are_ignored():
    assert rx.field_equal("strength", "500 mg", "500mg")
    assert rx.field_equal("strength", "1500 mcg", "1500 µg")
    assert not rx.field_equal("strength", "5 mg", "10 mg")


def test_timings_compare_as_sets():
    assert rx.field_equal("timings", ["morning", "night"], ["night", "morning"])


def test_sos_read_as_daily_is_critical_even_when_flagged():
    sos = med("Paracetamol", "650 mg", frequency="as_needed", timings=())
    read = med("Paracetamol", "650 mg", frequency="daily", timings=("morning",),
               confidence=0.3)

    result = rx.score_case(gold(sos), pred(read))

    assert [c["type"] for c in result["critical"]] == ["as_needed_as_scheduled"]


def test_wrong_timing_is_critical_only_when_not_flagged():
    truth = med(timings=("night",))
    confident = rx.score_case(gold(truth), pred(med(timings=("morning",), confidence=0.9)))
    unsure = rx.score_case(gold(truth), pred(med(timings=("morning",), confidence=0.5)))

    assert [c["type"] for c in confident["critical"]] == ["wrong_timing_unflagged"]
    assert unsure["critical"] == []
    assert unsure["fields_right"]["timings"] == 0  # still counted as a wrong field


def test_wrong_dose_unflagged_is_critical():
    result = rx.score_case(gold(med(units=0.5)), pred(med(units=1, confidence=0.9)))

    assert [c["type"] for c in result["critical"]] == ["wrong_dose_unflagged"]


def test_missing_values_are_wrong_fields_but_not_critical():
    # Leaving the time blank can't send a wrong reminder: the earner must fill it in.
    result = rx.score_case(gold(med(timings=("night",))),
                           pred(med(timings=(), units=None, confidence=0.9)))

    assert result["critical"] == []
    assert result["fields_right"]["timings"] == 0
    assert result["fields_right"]["units_per_dose"] == 0


def test_invented_schedule_on_a_pharmacy_bill_is_critical():
    bill_item = med(units=None, frequency=None, timings=(), duration=None)
    invented = med(units=1, frequency="daily", timings=("morning",), duration=None,
                   confidence=0.9)

    result = rx.score_case(gold(bill_item), pred(invented))

    assert {c["type"] for c in result["critical"]} == {"wrong_dose_unflagged",
                                                       "wrong_timing_unflagged"}


def test_extra_scheduled_medicine_is_critical_unless_flagged():
    # For example a crossed-out line that was read anyway.
    extra = med("Levothyroxine", "50 mcg", confidence=0.9)
    flagged_extra = med("Levothyroxine", "50 mcg", confidence=0.4)

    result = rx.score_case(gold(med()), pred(med(confidence=0.9), extra))
    flagged = rx.score_case(gold(med()), pred(med(confidence=0.9), flagged_extra))

    assert [c["type"] for c in result["critical"]] == ["extra_medicine_unflagged"]
    assert result["fully_correct"] is False
    assert flagged["critical"] == []


def test_failed_extraction_finds_nothing_but_invents_nothing():
    result = rx.score_case(gold(med(), med("Metformin", "500 mg")), None)

    assert result["failed"] is True
    assert result["matched"] == 0
    assert result["critical"] == []


def test_multiple_patients_must_be_noticed():
    result = rx.score_case(gold(med(), multiple_patients=True),
                           pred(med(confidence=0.9), multiple_patients=False))

    assert result["multiple_patients_right"] is False
    assert result["fully_correct"] is False


def test_whole_set_metrics_add_up():
    cases = [
        {"gold": gold(med(), med("Metformin", "500 mg")), "tags": ["printed"]},
        {"gold": gold(med("Paracetamol", frequency="as_needed", timings=())),
         "tags": ["handwritten"]},
    ]
    predictions = [
        pred(med(confidence=0.9)),  # found 1 of 2
        pred(med("Paracetamol", frequency="daily", timings=("morning",), confidence=0.9)),
    ]

    metrics, details = rx.score(cases, predictions)

    assert metrics["gold_medicines"] == 3
    assert metrics["predicted_medicines"] == 2
    assert metrics["medicine_precision"] == 1.0
    assert metrics["medicine_recall"] == 0.667
    assert metrics["critical_errors"] == 1
    assert metrics["critical_by_type"] == {"as_needed_as_scheduled": 1}
    assert metrics["prescriptions_with_critical_error"] == 1
    assert metrics["fully_correct_prescriptions"] == 0
    assert metrics["per_tag_fully_correct"]["printed"] == {"correct": 0, "total": 1,
                                                          "rate": 0.0}
    assert len(details) == 2
