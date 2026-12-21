"""Scoring for eval E6 (evals/lab_scoring.py), on small hand-worked examples.

The scoring code produces every E6 number in REPORT.md, so each rule is
checked here on a case where the right answer is known.
"""

from evals import lab_scoring


def gold_result(test="hba1c", value=7.2, unit="%", low=4.0, high=5.6):
    return {"test": test, "value": value, "unit": unit, "ref_low": low, "ref_high": high}


def pred_result(test="hba1c", value=7.2, unit="%", low=4.0, high=5.6, confidence=0.95):
    return {"test": test, "name_on_report": "HbA1c", "value": value, "unit": unit,
            "ref_low": low, "ref_high": high, "confidence": confidence}


def gold(*results, date="2026-11-05", is_lab=True):
    return {"is_lab_report": is_lab, "collected_on": date, "results": list(results),
            "untracked": []}


def pred(*results, date="2026-11-05", is_lab=True):
    return {"is_lab_report": is_lab, "collected_on": date, "results": list(results),
            "other_tests": [], "unreadable_parts": []}


def case(g, tags=("source:synthetic",)):
    return {"id": "x", "image": "images/x.jpg", "tags": list(tags), "gold": g}


def critical_types(details):
    return [c["type"] for c in details["critical"]]


def test_a_perfect_reading_scores_full_marks():
    g = gold(gold_result(), gold_result("glucose_fasting", 126, "mg/dL", 70, 100))
    p = pred(pred_result(), pred_result("glucose_fasting", 126.0, "mg/dl", 70, 100))

    metrics, details = lab_scoring.score([case(g)], [p])

    assert metrics["result_precision"] == metrics["result_recall"] == 1.0
    assert metrics["value_accuracy"] == metrics["unit_accuracy"] == metrics["range_accuracy"] == 1.0
    assert metrics["date_accuracy"] == metrics["doc_type_accuracy"] == 1.0
    assert metrics["critical_errors"] == 0
    assert metrics["fully_correct_reports"] == 1
    assert details[0]["missed"] == details[0]["extra"] == []


def test_a_wrong_value_is_critical_only_when_not_flagged():
    g = gold(gold_result(value=7.2))

    # 8.2 for 7.2: a real-looking number, so only the model's confidence can flag it.
    sure = lab_scoring.score_case(g, pred(pred_result(value=8.2, confidence=0.95)))
    unsure = lab_scoring.score_case(g, pred(pred_result(value=8.2, confidence=0.4)))

    assert critical_types(sure) == ["wrong_value_unflagged"]
    assert critical_types(unsure) == []  # highlighted on the review screen
    assert not unsure["fully_correct"]


def test_an_impossible_value_is_flagged_so_not_critical():
    # 6.1 mmol/L read as mg/dL: the app's possible-range check highlights it.
    g = gold(gold_result("glucose_fasting", 6.1, "mmol/L", 3.9, 5.6))
    p = pred(pred_result("glucose_fasting", 6.1, "mg/dL", 3.9, 5.6, confidence=0.95))

    details = lab_scoring.score_case(g, p)

    assert details["compared"][0]["flagged"]
    assert critical_types(details) == []
    assert not details["compared"][0]["unit_right"]


def test_a_unit_from_another_scale_is_critical():
    # Sugar printed in mmol/L, given as mg/dL with a converted number.
    g = gold(gold_result("glucose_fasting", 7.8, "mmol/L", 3.9, 5.6))
    p = pred(pred_result("glucose_fasting", 140, "mg/dL", 70, 100))

    assert critical_types(lab_scoring.score_case(g, p)) == ["wrong_value_unflagged",
                                                             "wrong_unit_unflagged"]


def test_spellings_of_the_same_unit_match():
    assert lab_scoring.same_unit("tsh", "mIU/L", "µIU/mL")
    assert lab_scoring.same_unit("hemoglobin", "gm%", "g/dL")
    assert lab_scoring.same_unit("sodium", "mEq/L", "mmol/L")
    assert lab_scoring.same_unit("glucose_fasting", "mmol/L", "mmol/l")
    assert not lab_scoring.same_unit("glucose_fasting", "mmol/L", "mg/dL")
    assert not lab_scoring.same_unit("hba1c", "%", None)


def test_a_number_for_a_value_printed_as_a_limit_is_critical():
    # "< 3.0" printed: the gold value is null, and the model must not make one up.
    g = gold(gold_result("vitamin_d", None, "ng/mL", 30, 100))

    guessed = lab_scoring.score_case(g, pred(pred_result("vitamin_d", 3.0, "ng/mL", 30, 100)))
    left_empty = lab_scoring.score_case(g, pred(pred_result("vitamin_d", None, "ng/mL", 30, 100)))

    assert critical_types(guessed) == ["guessed_value_unflagged"]
    assert critical_types(left_empty) == []
    assert left_empty["fully_correct"]


def test_a_missing_value_is_not_critical():
    g = gold(gold_result(value=7.2))

    details = lab_scoring.score_case(g, pred(pred_result(value=None)))

    assert critical_types(details) == []
    assert not details["compared"][0]["value_right"]


def test_a_row_mapped_to_the_wrong_test_is_an_extra_result():
    # The estimated average glucose under HbA1c, read as a random sugar.
    g = gold(gold_result())
    p = pred(pred_result(), pred_result("glucose_random", 160, "mg/dL", None, None))

    metrics, details = lab_scoring.score([case(g)], [p])

    assert critical_types(details[0]) == ["extra_result_unflagged"]
    assert details[0]["extra"] == ["glucose_random"]
    assert metrics["result_precision"] == 0.5
    assert metrics["result_recall"] == 1.0


def test_an_extra_result_with_no_number_or_a_flag_is_not_critical():
    g = gold(gold_result())
    no_number = pred(pred_result(), pred_result("glucose_random", None, "", None, None))
    flagged = pred(pred_result(), pred_result("glucose_random", 160, "mg/dL", None, None,
                                              confidence=0.3))

    assert critical_types(lab_scoring.score_case(g, no_number)) == []
    assert critical_types(lab_scoring.score_case(g, flagged)) == []


def test_a_test_given_twice_pairs_the_copy_with_the_right_value():
    # BUN (13.9) read as a second urea next to the real urea (29.8).
    g = gold(gold_result("urea", 29.8, "mg/dL", 13, 43))
    p = pred(pred_result("urea", 13.9, "mg/dL", 7, 20), pred_result("urea", 29.8, "mg/dL", 13, 43))

    details = lab_scoring.score_case(g, p)

    assert details["compared"][0]["value_right"]
    assert details["extra"] == ["urea"]
    # Both copies are highlighted, and approval refuses a test twice, so the
    # earner must pick one: not critical.
    assert details["flagged"] == 2
    assert critical_types(details) == []


def test_values_from_a_document_that_isnt_a_lab_report_are_critical_once():
    # A discharge summary that mentions a sugar value.
    g = gold(date=None, is_lab=False)
    read_as_lab = pred(pred_result("glucose_random", 222, "mg/dL", None, None),
                       pred_result("hba1c", 8.1, "%", None, None), date="2026-11-20")
    told_apart = pred(date=None, is_lab=False)

    wrong = lab_scoring.score_case(g, read_as_lab)
    right = lab_scoring.score_case(g, told_apart)

    assert critical_types(wrong) == ["results_from_non_lab_document"]
    assert not wrong["doc_type_right"]
    assert critical_types(right) == []
    assert right["fully_correct"]


def test_a_wrong_sample_date_is_critical_but_a_missing_one_is_not():
    g = gold(gold_result(), date="2026-11-05")

    swapped = lab_scoring.score_case(g, pred(pred_result(), date="2026-05-11"))
    missing = lab_scoring.score_case(g, pred(pred_result(), date=None))

    assert critical_types(swapped) == ["wrong_date"]
    assert critical_types(missing) == []
    assert not missing["date_right"] and not missing["fully_correct"]


def test_a_report_date_given_as_the_sample_date_is_critical():
    # Only a report date is printed: the sample date must be null.
    g = gold(gold_result(), date=None)

    assert critical_types(lab_scoring.score_case(g, pred(pred_result(), date="2026-11-06"))) == [
        "wrong_date"]
    assert lab_scoring.score_case(g, pred(pred_result(), date=None))["fully_correct"]


def test_a_range_must_match_both_limits():
    # "Desirable: < 200" gives only a high limit.
    g = gold(gold_result("cholesterol_total", 209, "mg/dL", None, 200))

    right = lab_scoring.score_case(g, pred(pred_result("cholesterol_total", 209, "mg/dL",
                                                       None, 200)))
    wrong = lab_scoring.score_case(g, pred(pred_result("cholesterol_total", 209, "mg/dL",
                                                       125, 200)))

    assert right["compared"][0]["range_right"]
    assert not wrong["compared"][0]["range_right"]
    assert critical_types(wrong) == []  # the range only labels a value; it isn't charted


def test_a_failed_extraction_scores_zero_without_crashing():
    g = gold(gold_result())

    metrics, details = lab_scoring.score([case(g)], [None])

    assert metrics["failed_extractions"] == 1
    assert metrics["result_recall"] == 0.0
    assert metrics["doc_type_accuracy"] == metrics["date_accuracy"] == 0.0
    assert metrics["critical_errors"] == 0
    assert details[0]["missed"] == ["hba1c"]


def test_metrics_per_test_per_tag_and_flags():
    cases = [case(gold(gold_result(), gold_result("tsh", 5.89, "µIU/mL", 0.27, 4.2)),
                  tags=["source:synthetic", "hindi"]),
             case(gold(gold_result("tsh", 0.53, "mIU/L", 0.4, 4.5)), tags=["source:synthetic"])]
    predictions = [pred(pred_result(value=7.2), pred_result("tsh", 5.98, "µIU/mL", 0.27, 4.2,
                                                            confidence=0.5)),
                   pred(pred_result("tsh", 0.53, "mIU/L", 0.4, 4.5))]

    metrics, _ = lab_scoring.score(cases, predictions)

    assert metrics["per_test"]["tsh"] == {"gold": 2, "found": 2, "value_right": 1}
    assert metrics["per_test"]["hba1c"] == {"gold": 1, "found": 1, "value_right": 1}
    assert metrics["per_test"]["ldl"] == {"gold": 0, "found": 0, "value_right": 0}
    assert metrics["wrong_values_flagged"] == {"flagged": 1, "total": 1}
    assert metrics["flagged_share"] == round(1 / 3, 3)
    assert metrics["per_tag_fully_correct"]["hindi"] == {"correct": 0, "total": 1, "rate": 0.0}
    assert metrics["per_tag_fully_correct"]["source:synthetic"]["correct"] == 1
    assert metrics["value_accuracy"] == round(2 / 3, 3)
