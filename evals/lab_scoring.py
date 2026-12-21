"""Scoring for eval E6: lab report extraction.

How a prediction is compared with the gold label:
  1. Results are paired by test. A gold label has each tracked test at most
     once; if the model gave a test twice, the copy whose value matches is
     paired and the other one is extra. Unpaired gold results are *missed*;
     unpaired predicted ones are *extra* (a row mapped to the wrong test, such
     as the estimated average glucose read as a sugar result).
  2. For each pair, the value, the unit and the lab's range are compared. A
     value must match as printed: it is never converted. Two spellings of the
     same unit match ("mg/dl" and "mg/dL", or "mIU/L" and "µIU/mL" for TSH).
  3. Each report's sample date and "is this a lab report?" are compared too.
  4. **Critical errors** are mistakes that would put a wrong point on a chart,
     or a wrong date, unless the earner spots them (SCOPE section 8, E6):
       - a value or a unit that differs from the printed one, not flagged
       - a number for a value printed as a limit ("< 8.0"), not flagged
       - an extra result (a row mapped to the wrong test), not flagged
       - results, not flagged, from a document that isn't a lab report
       - a sample date that differs from the printed collection date, or a
         date when only a report date is printed
     "Flagged" means the review screen highlights the value, by the app's own
     rule (app.services.lab_tests.review_flags: the model was unsure, the value
     can't be real, or the same test was read twice). A result with no number can't
     reach a chart until the earner types one in, so it is never critical, and
     nor is a *missing* value, unit or date: the review screen can't approve
     without them.
"""

import math
from collections import defaultdict

from app.services.lab_tests import TEST_KEYS, is_chart_unit, normalise_unit, review_flags


def same_number(gold: float | None, pred: float | None) -> bool:
    if gold is None or pred is None:
        return gold is None and pred is None
    return math.isclose(float(gold), float(pred), rel_tol=1e-9, abs_tol=1e-6)


def same_unit(test: str, gold: str | None, pred: str | None) -> bool:
    """The same spelling, or two spellings of the test's chart unit."""
    if normalise_unit(gold) == normalise_unit(pred):
        return True
    return is_chart_unit(test, gold) and is_chart_unit(test, pred)


def match_results(gold: list[dict], pred: list[dict]) -> list[tuple[int, int]]:
    """Pair gold and predicted results by test; a matching value wins a tie."""
    pairs, used = [], set()
    for gi, g in enumerate(gold):
        same_test = [pi for pi, p in enumerate(pred) if p["test"] == g["test"] and pi not in used]
        if not same_test:
            continue
        best = next((pi for pi in same_test if same_number(g["value"], pred[pi]["value"])),
                    same_test[0])
        pairs.append((gi, best))
        used.add(best)
    return pairs


def score_case(gold: dict, pred: dict | None) -> dict:
    """Compare one report. `pred` is None when the extraction failed."""
    gold_results = gold["results"]
    pred_results = [] if pred is None else pred["results"]
    pairs = match_results(gold_results, pred_results)
    flags = review_flags(pred_results)

    compared, critical = [], []
    for gi, pi in pairs:
        g, p = gold_results[gi], pred_results[pi]
        row = {
            "test": g["test"],
            "value_right": same_number(g["value"], p["value"]),
            "unit_right": same_unit(g["test"], g["unit"], p["unit"]),
            "range_right": same_number(g["ref_low"], p["ref_low"])
            and same_number(g["ref_high"], p["ref_high"]),
            "flagged": flags[pi],
        }
        compared.append(row)
        if row["flagged"] or p["value"] is None:
            continue  # highlighted for review, or no number that could reach a chart
        if g["value"] is None:
            critical.append({"type": "guessed_value_unflagged", "test": g["test"]})
        elif not row["value_right"]:
            critical.append({"type": "wrong_value_unflagged", "test": g["test"]})
        if p["unit"] and not row["unit_right"]:
            critical.append({"type": "wrong_unit_unflagged", "test": g["test"]})

    paired_gold = {gi for gi, _ in pairs}
    paired = {pi for _, pi in pairs}
    extras = [p for pi, p in enumerate(pred_results) if pi not in paired]
    unflagged = [p for pi, p in enumerate(pred_results)
                 if pi not in paired and p["value"] is not None and not flags[pi]]
    if gold["is_lab_report"]:
        critical += [{"type": "extra_result_unflagged", "test": p["test"]} for p in unflagged]
    elif unflagged:
        critical.append({"type": "results_from_non_lab_document"})

    pred_date = None if pred is None else pred["collected_on"]
    date_right = pred_date == gold["collected_on"]
    if gold["is_lab_report"] and pred_date is not None and not date_right:
        critical.append({"type": "wrong_date", "given": pred_date,
                         "printed": gold["collected_on"]})

    doc_type_right = pred is not None and pred["is_lab_report"] == gold["is_lab_report"]
    fully_correct = (
        doc_type_right
        and (date_right or not gold["is_lab_report"])
        and len(pairs) == len(gold_results) == len(pred_results)
        and all(r["value_right"] and r["unit_right"] and r["range_right"] for r in compared)
    )
    return {
        "failed": pred is None,
        "gold_count": len(gold_results),
        "pred_count": len(pred_results),
        "matched": len(pairs),
        "compared": compared,
        "missed": [g["test"] for gi, g in enumerate(gold_results) if gi not in paired_gold],
        "extra": [p["test"] for p in extras],
        "flagged": sum(flags),
        "doc_type_right": doc_type_right,
        "date_right": date_right,
        "critical": critical,
        "fully_correct": fully_correct,
    }


def _share(part: int, whole: int) -> float:
    return round(part / whole, 3) if whole else 0.0


def score(cases: list[dict], predictions: list[dict | None]) -> tuple[dict, list[dict]]:
    """Return (metrics for the whole set, per-report details)."""
    details = [score_case(c["gold"], p) for c, p in zip(cases, predictions, strict=True)]
    gold_n = sum(d["gold_count"] for d in details)
    pred_n = sum(d["pred_count"] for d in details)
    compared = [r for d in details for r in d["compared"]]
    lab_reports = [d for c, d in zip(cases, details, strict=True) if c["gold"]["is_lab_report"]]

    critical_by_type: dict[str, int] = defaultdict(int)
    for d in details:
        for c in d["critical"]:
            critical_by_type[c["type"]] += 1

    # Per test: how often it was found, and its value read right.
    per_test = {key: {"gold": 0, "found": 0, "value_right": 0} for key in TEST_KEYS}
    for c in cases:
        for r in c["gold"]["results"]:
            per_test[r["test"]]["gold"] += 1
    for r in compared:
        per_test[r["test"]]["found"] += 1
        per_test[r["test"]]["value_right"] += r["value_right"]

    tag_totals: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for case, d in zip(cases, details, strict=True):
        for tag in case["tags"]:
            tag_totals[tag][0] += d["fully_correct"]
            tag_totals[tag][1] += 1

    wrong_values = [r for r in compared if not r["value_right"]]
    metrics = {
        "n": len(cases),
        "gold_results": gold_n,
        "predicted_results": pred_n,
        "matched_results": len(compared),
        "result_precision": _share(len(compared), pred_n),
        "result_recall": _share(len(compared), gold_n),
        "value_accuracy": _share(sum(r["value_right"] for r in compared), len(compared)),
        "unit_accuracy": _share(sum(r["unit_right"] for r in compared), len(compared)),
        "range_accuracy": _share(sum(r["range_right"] for r in compared), len(compared)),
        "date_accuracy": _share(sum(d["date_right"] for d in lab_reports), len(lab_reports)),
        "doc_type_accuracy": _share(sum(d["doc_type_right"] for d in details), len(details)),
        "critical_errors": sum(critical_by_type.values()),
        "critical_by_type": dict(critical_by_type),
        "reports_with_critical_error": sum(bool(d["critical"]) for d in details),
        "fully_correct_reports": sum(d["fully_correct"] for d in details),
        # Of the values read wrong, how many the review screen highlights.
        "wrong_values_flagged": {"flagged": sum(r["flagged"] for r in wrong_values),
                                 "total": len(wrong_values)},
        "flagged_share": _share(sum(d["flagged"] for d in details), pred_n),
        "failed_extractions": sum(d["failed"] for d in details),
        "per_test": per_test,
        "per_tag_fully_correct": {
            tag: {"correct": c, "total": t, "rate": round(c / t, 3)}
            for tag, (c, t) in sorted(tag_totals.items())
        },
    }
    return metrics, details
