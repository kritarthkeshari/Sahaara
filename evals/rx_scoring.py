"""Scoring for eval E1: prescription extraction.

How a prediction is compared with the gold label:
  1. Medicines are paired up by name (normalised, fuzzy match >= 0.8, best
     pairs first). Unpaired gold medicines are *missed*; unpaired predicted
     ones are *extra* (invented, or a crossed-out line that was read anyway).
  2. For each pair, each field is compared: strength, form, dose, frequency,
     timings, days of the week, duration.
  3. **Critical errors** are mistakes that would send the parent a wrong
     reminder (SCOPE section 8):
       - an as-needed (SOS/PRN) medicine read as daily or weekly
       - a wrong dose, timing or day the model did NOT flag (confidence >= 0.70)
       - an extra medicine with a schedule, not flagged
     A *missing* value (null) is not critical: the app can't schedule a
     reminder without it, so the earner fills it in on the review screen.
"""

import re
from collections import defaultdict
from difflib import SequenceMatcher

FLAG_THRESHOLD = 0.70  # same as app.services.rx_extraction.CONFIDENCE_THRESHOLD
FIELDS = ["strength", "form", "units_per_dose", "frequency", "timings", "days_of_week",
          "duration_days"]
DROP_WORDS = {"tab", "tablet", "tablets", "t", "cap", "capsule", "capsules", "inj", "syp",
              "syrup"}


def normalise_name(name: str) -> str:
    words = re.sub(r"[^a-z0-9 ]", " ", name.lower().replace("+", " ")).split()
    return " ".join(w for w in words if w not in DROP_WORDS)


def name_similarity(a: str, b: str) -> float:
    a, b = normalise_name(a), normalise_name(b)
    if a == b:
        return 1.0
    words_a, words_b = set(a.split()), set(b.split())
    if words_a and words_b and (words_a <= words_b or words_b <= words_a):
        return 0.95  # "calcium vitamin d3" vs "calcium carbonate vitamin d3"
    return SequenceMatcher(None, a, b).ratio()


def normalise_strength(value: str | None) -> str | None:
    if value is None:
        return None
    return value.lower().replace(" ", "").replace("µg", "mcg").replace("ug", "mcg")


def field_equal(field: str, gold, pred) -> bool:
    if field == "strength":
        return normalise_strength(gold) == normalise_strength(pred)
    if field in ("timings", "days_of_week"):
        return set(gold or []) == set(pred or [])
    if field == "units_per_dose":
        if gold is None or pred is None:
            return gold is None and pred is None
        return abs(float(gold) - float(pred)) < 1e-6
    if field == "form":
        return (gold or "").lower() == (pred or "").lower()
    return gold == pred


def is_missing(field: str, pred) -> bool:
    return pred is None or (field in ("timings", "days_of_week") and not pred)


def is_wrong(field: str, gold_med: dict, pred_med: dict) -> bool:
    """A value was given and it's different from the gold label (not just missing)."""
    value = pred_med[field]
    return not is_missing(field, value) and not field_equal(field, gold_med[field], value)


def match_medicines(gold: list[dict], pred: list[dict]) -> list[tuple[int, int]]:
    """Pair gold and predicted medicines by name, best matches first."""
    candidates = sorted(
        ((name_similarity(g["name"], p["name"]), gi, pi)
         for gi, g in enumerate(gold) for pi, p in enumerate(pred)),
        reverse=True,
    )
    used_g, used_p, pairs = set(), set(), []
    for sim, gi, pi in candidates:
        if sim >= 0.8 and gi not in used_g and pi not in used_p:
            pairs.append((gi, pi))
            used_g.add(gi)
            used_p.add(pi)
    return sorted(pairs)


def score_case(gold: dict, pred: dict | None) -> dict:
    """Compare one prescription. `pred` is None when the extraction failed."""
    gold_meds = gold["medicines"]
    pred_meds = [] if pred is None else pred["medicines"]
    pairs = match_medicines(gold_meds, pred_meds)

    fields_right = {f: 0 for f in FIELDS}
    critical = []
    for gi, pi in pairs:
        g, p = gold_meds[gi], pred_meds[pi]
        flagged = p.get("confidence", 1.0) < FLAG_THRESHOLD
        for f in FIELDS:
            fields_right[f] += field_equal(f, g[f], p[f])

        if g["frequency"] == "as_needed" and p["frequency"] in ("daily", "weekly"):
            critical.append({"type": "as_needed_as_scheduled", "medicine": g["name"]})
            continue
        if flagged:
            continue
        if is_wrong("units_per_dose", g, p):
            critical.append({"type": "wrong_dose_unflagged", "medicine": g["name"]})
        if any(is_wrong(f, g, p) for f in ("timings", "days_of_week", "frequency")):
            critical.append({"type": "wrong_timing_unflagged", "medicine": g["name"]})

    matched_p = {pi for _, pi in pairs}
    for pi, p in enumerate(pred_meds):
        if pi in matched_p:
            continue
        scheduled = p["frequency"] in ("daily", "weekly") and bool(p["timings"])
        if scheduled and p.get("confidence", 1.0) >= FLAG_THRESHOLD:
            critical.append({"type": "extra_medicine_unflagged", "medicine": p["name"]})

    fully_correct = (
        pred is not None
        and len(pairs) == len(gold_meds) == len(pred_meds)
        and all(v == len(pairs) for v in fields_right.values())
        and pred["multiple_patients"] == gold["multiple_patients"]
    )
    return {
        "failed": pred is None,
        "gold_count": len(gold_meds),
        "pred_count": len(pred_meds),
        "matched": len(pairs),
        "fields_right": fields_right,
        "flagged": sum(p.get("confidence", 1.0) < FLAG_THRESHOLD for p in pred_meds),
        "critical": critical,
        "multiple_patients_right": pred is not None
        and pred["multiple_patients"] == gold["multiple_patients"],
        "fully_correct": fully_correct,
    }


def score(cases: list[dict], predictions: list[dict | None]) -> tuple[dict, list[dict]]:
    """Return (metrics for the whole set, per-case details)."""
    details = [score_case(c["gold"], p) for c, p in zip(cases, predictions, strict=True)]
    gold_n = sum(d["gold_count"] for d in details)
    pred_n = sum(d["pred_count"] for d in details)
    matched = sum(d["matched"] for d in details)
    precision = matched / pred_n if pred_n else 0.0
    recall = matched / gold_n if gold_n else 0.0

    critical_by_type: dict[str, int] = defaultdict(int)
    for d in details:
        for c in d["critical"]:
            critical_by_type[c["type"]] += 1

    tag_totals: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for case, d in zip(cases, details, strict=True):
        for tag in case["tags"]:
            tag_totals[tag][0] += d["fully_correct"]
            tag_totals[tag][1] += 1

    metrics = {
        "n": len(cases),
        "gold_medicines": gold_n,
        "predicted_medicines": pred_n,
        "matched_medicines": matched,
        "medicine_precision": round(precision, 3),
        "medicine_recall": round(recall, 3),
        "field_accuracy": {
            f: round(sum(d["fields_right"][f] for d in details) / matched, 3) if matched else 0.0
            for f in FIELDS
        },
        "critical_errors": sum(critical_by_type.values()),
        "critical_by_type": dict(critical_by_type),
        "prescriptions_with_critical_error": sum(bool(d["critical"]) for d in details),
        "fully_correct_prescriptions": sum(d["fully_correct"] for d in details),
        "flagged_share": round(sum(d["flagged"] for d in details) / pred_n, 3) if pred_n else 0.0,
        "multiple_patients_accuracy": round(
            sum(d["multiple_patients_right"] for d in details) / len(details), 3),
        "failed_extractions": sum(d["failed"] for d in details),
        "per_tag_fully_correct": {
            tag: {"correct": c, "total": t, "rate": round(c / t, 3)}
            for tag, (c, t) in sorted(tag_totals.items())
        },
    }
    return metrics, details
