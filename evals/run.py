"""Eval runner: scores a version of an AI feature against a labelled dataset.

Run inside Docker (the evals folder is mounted into the api container):

    docker compose run --rm api python -m evals.run --suite intent --version v1
    docker compose run --rm api python -m evals.run --suite rx --version v1

Suites: `intent` (E2, parent replies) and `rx` (E1, prescription photos).

It writes:
  - evals/results/<suite>_<version>_<timestamp>.json  (every prediction + metrics)
  - evals/REPORT.md, rebuilt from all results files    (the summary reviewers read)

Every number in REPORT.md comes from the results files. Never edit it by hand;
`python -m evals.run --report-only` rebuilds it.
"""

import argparse
import json
import os
from collections import Counter, defaultdict
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

EVALS_DIR = Path(__file__).parent
REPORT = EVALS_DIR / "REPORT.md"
RESULTS_DIR = EVALS_DIR / "results"

INTENT_LABELS = ["taken", "not_yet", "refill", "help", "unknown"]


def load_cases(suite: str) -> list[dict]:
    path = EVALS_DIR / "datasets" / suite / "cases.jsonl"
    with path.open(encoding="utf8") as f:
        return [json.loads(line) for line in f if line.strip()]


def get_intent_classifier(version: str) -> Callable[[str], object]:
    """Return the function that classifies one reply for this version.

    v1 returns a plain intent string. v2 returns an IntentResult that also
    carries the LLM call record (tokens, cost, latency) when Claude was called.
    """
    if version == "v1":
        from app.services.intent_rules import classify

        return classify
    if version == "v2":
        require_api_key()
        from app.services.intent_parser import classify

        return classify
    raise SystemExit(f"Unknown version for intent suite: {version}")


def require_api_key() -> None:
    """LLM versions cost real credits: stop early without a key, rather than
    recording a whole run of failed calls."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("ANTHROPIC_API_KEY is not set. Add it to .env (see .env.example).")


def get_rx_extractor(version: str) -> Callable[[bytes, str], tuple]:
    """Return the function that reads one prescription image for this version."""
    if version == "v1":
        require_api_key()
        from app.services.rx_extraction import extract

        return extract
    raise SystemExit(f"Unknown version for rx suite: {version}")


def llm_stats(results: list[object]) -> dict:
    """Cost and latency of the LLM calls made during a run (v2 only)."""
    calls = [r.call for r in results if getattr(r, "call", None) is not None]
    sources = Counter(getattr(r, "source", "rules") for r in results)
    if not calls:
        return {"llm_calls": 0, "total_cost_usd": 0.0, "sources": dict(sources)}
    latencies = sorted(c.latency_ms for c in calls)
    statuses = Counter(str(c.status) for c in calls)
    return {
        "llm_calls": len(calls),
        "failed_calls": sum(n for s, n in statuses.items() if s != "ok"),
        "statuses": dict(statuses),
        "total_cost_usd": float(sum(c.cost_usd for c in calls)),
        "mean_cost_usd": float(sum(c.cost_usd for c in calls) / len(calls)),
        "input_tokens": sum(c.input_tokens for c in calls),
        "output_tokens": sum(c.output_tokens for c in calls),
        "latency_ms_p50": latencies[len(latencies) // 2],
        "latency_ms_p95": latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))],
        "sources": dict(sources),
    }


def score(cases: list[dict], predictions: list[str], labels: list[str]) -> dict:
    """Accuracy, per-label precision/recall/F1, macro F1, and accuracy per tag."""
    gold = [c["label"] for c in cases]
    correct = sum(g == p for g, p in zip(gold, predictions, strict=True))

    per_label = {}
    for label in labels:
        tp = sum(g == label and p == label for g, p in zip(gold, predictions, strict=True))
        fp = sum(g != label and p == label for g, p in zip(gold, predictions, strict=True))
        fn = sum(g == label and p != label for g, p in zip(gold, predictions, strict=True))
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_label[label] = {
            "support": tp + fn,
            "precision": round(precision, 3),
            "recall": round(recall, 3),
            "f1": round(f1, 3),
        }

    # Confusion matrix: confusion[gold][predicted] = count
    confusion = {g: dict(Counter(p for gg, p in zip(gold, predictions, strict=True) if gg == g))
                 for g in labels}

    # Accuracy per tag (for example: how does it do on typos? on Devanagari?)
    tag_totals: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for case, pred in zip(cases, predictions, strict=True):
        for tag in case["tags"]:
            tag_totals[tag][0] += case["label"] == pred
            tag_totals[tag][1] += 1
    per_tag = {tag: {"correct": c, "total": t, "accuracy": round(c / t, 3)}
               for tag, (c, t) in sorted(tag_totals.items())}

    return {
        "n": len(cases),
        "accuracy": round(correct / len(cases), 3),
        "macro_f1": round(sum(v["f1"] for v in per_label.values()) / len(labels), 3),
        "per_label": per_label,
        "confusion": confusion,
        "per_tag": per_tag,
    }


def _when(stamp: str) -> str:
    """20261216T133157Z -> 2026-12-16 13:31"""
    return datetime.strptime(stamp, "%Y%m%dT%H%M%SZ").strftime("%Y-%m-%d %H:%M")


def _llm_cells(metrics: dict) -> str:
    llm = metrics.get("llm") or {"llm_calls": 0, "total_cost_usd": 0.0}
    latency = llm.get("latency_ms_p50", "n/a")
    return f"{llm['llm_calls']} | {llm['total_cost_usd']:.6f} | {latency}"


def intent_row(run: dict, results_file: str) -> str:
    m = run["metrics"]
    help_recall = m["per_label"].get("help", {}).get("recall", "")
    return (
        f"| {_when(run['run_at_utc'])} | intent | {run['version']} | {m['n']} "
        f"| {m['accuracy']:.3f} | {m['macro_f1']:.3f} | {help_recall} | {_llm_cells(m)} "
        f"| `{results_file}` | {run.get('note', '')} |"
    )


def rx_row(run: dict, results_file: str) -> str:
    m = run["metrics"]
    f = m["field_accuracy"]
    return (
        f"| {_when(run['run_at_utc'])} | rx | {run['version']} | {m['n']} "
        f"| {m['medicine_precision']:.3f} | {m['medicine_recall']:.3f} "
        f"| {f['units_per_dose']:.3f} | {f['timings']:.3f} | {f['frequency']:.3f} "
        f"| {f['strength']:.3f} | {m['critical_errors']} "
        f"| {m['critical_by_type'].get('as_needed_as_scheduled', 0)} "
        f"| {m['fully_correct_prescriptions']} | {_llm_cells(m)} "
        f"| `{results_file}` | {run.get('note', '')} |"
    )


def write_report() -> None:
    """Rebuild REPORT.md from every results file (oldest run first)."""
    runs = []
    for path in sorted(RESULTS_DIR.glob("*.json")):
        run = json.loads(path.read_text(encoding="utf8"))
        runs.append((run["run_at_utc"], run, f"results/{path.name}"))
    runs.sort(key=lambda r: r[0])

    lines = [
        "# Eval report",
        "",
        "Built by `evals/run.py` from the files in `evals/results/`. "
        "Numbers are never edited by hand. What they mean: [FINDINGS.md](FINDINGS.md).",
        "",
        "## E2: reply intent",
        "",
        "| Date (UTC) | Suite | Version | Cases | Accuracy | Macro F1 | Help recall "
        "| LLM calls | Cost (USD) | p50 latency (ms) | Results file | Note |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
        *[intent_row(run, f) for _, run, f in runs if run["suite"] == "intent"],
        "",
        "## E1: prescription extraction",
        "",
        "Field accuracy is measured on the medicines that were found. Critical errors would "
        "send a wrong reminder (see `evals/rx_scoring.py`).",
        "",
        "| Date (UTC) | Suite | Version | Prescriptions | Medicine precision | Medicine recall "
        "| Dose acc. | Timing acc. | Frequency acc. | Strength acc. | Critical errors "
        "| As-needed read as scheduled | Fully correct | LLM calls | Cost (USD) "
        "| p50 latency (ms) | Results file | Note |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
        *[rx_row(run, f) for _, run, f in runs if run["suite"] == "rx"],
        "",
    ]
    REPORT.write_text("\n".join(lines), encoding="utf8", newline="\n")


def run_intent(version: str) -> tuple[dict, list[dict]]:
    cases = load_cases("intent")
    classify = get_intent_classifier(version)
    raw = [classify(c["text"]) for c in cases]
    predictions = [r if isinstance(r, str) else r.intent for r in raw]
    metrics = score(cases, predictions, INTENT_LABELS)
    metrics["llm"] = llm_stats(raw)
    rows = [
        {"id": c["id"], "text": c["text"], "label": c["label"], "predicted": p,
         "correct": c["label"] == p, "tags": c["tags"],
         "source": getattr(r, "source", "rules"),
         "confidence": getattr(r, "confidence", None),
         "llm_intent": getattr(r, "llm_intent", None)}
        for c, p, r in zip(cases, predictions, raw, strict=True)
    ]
    return metrics, rows


def run_rx(version: str) -> tuple[dict, list[dict]]:
    from evals import rx_scoring

    cases = load_cases("rx")
    extract = get_rx_extractor(version)
    predictions, calls = [], []
    for c in cases:
        image = (EVALS_DIR / "datasets" / "rx" / c["image"]).read_bytes()
        parsed, call = extract(image, "image/jpeg")
        predictions.append(None if parsed is None else parsed.model_dump())
        calls.append(SimpleNamespace(call=call, source="llm" if parsed else "llm_failed"))
        print(f"  {c['id']}: {'ok' if parsed else 'FAILED'} ({call.latency_ms} ms)")
    metrics, details = rx_scoring.score(cases, predictions)
    metrics["llm"] = llm_stats(calls)
    rows = [
        {"id": c["id"], "tags": c["tags"], "gold": c["gold"], "predicted": p, "score": d}
        for c, p, d in zip(cases, predictions, details, strict=True)
    ]
    return metrics, rows


def print_summary(suite: str, version: str, metrics: dict) -> None:
    print(f"{suite} {version}: {metrics['n']} cases")
    if suite == "intent":
        print(f"  accuracy  {metrics['accuracy']:.3f}")
        print(f"  macro F1  {metrics['macro_f1']:.3f}")
        for label, m in metrics["per_label"].items():
            print(f"  {label:8} P {m['precision']:.3f}  R {m['recall']:.3f}  "
                  f"F1 {m['f1']:.3f}  (n={m['support']})")
    else:
        print(f"  medicines  precision {metrics['medicine_precision']:.3f}  "
              f"recall {metrics['medicine_recall']:.3f}")
        print(f"  field accuracy {metrics['field_accuracy']}")
        print(f"  critical errors {metrics['critical_errors']} {metrics['critical_by_type']}")
        print(f"  fully correct {metrics['fully_correct_prescriptions']} of {metrics['n']}")
    llm = metrics["llm"]
    if llm["llm_calls"]:
        print(f"  LLM calls {llm['llm_calls']} (failed {llm['failed_calls']}), "
              f"cost ${llm['total_cost_usd']:.6f}, "
              f"latency p50 {llm['latency_ms_p50']} ms / p95 {llm['latency_ms_p95']} ms")


def main() -> None:
    parser = argparse.ArgumentParser(description="Score a version on an eval suite.")
    parser.add_argument("--suite", choices=["intent", "rx"])
    parser.add_argument("--version")
    parser.add_argument("--note", default="", help="Short note for the report row")
    parser.add_argument("--report-only", action="store_true",
                        help="Only rebuild REPORT.md from the saved results")
    args = parser.parse_args()

    if args.report_only:
        write_report()
        print("rebuilt REPORT.md")
        return
    if not args.suite or not args.version:
        parser.error("--suite and --version are required")

    metrics, rows = run_intent(args.version) if args.suite == "intent" else run_rx(args.version)

    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    RESULTS_DIR.mkdir(exist_ok=True)
    results_file = f"results/{args.suite}_{args.version}_{stamp}.json"
    (EVALS_DIR / results_file).write_text(
        json.dumps(
            {"suite": args.suite, "version": args.version, "run_at_utc": stamp,
             "note": args.note, "metrics": metrics, "predictions": rows},
            ensure_ascii=False, indent=2,
        ),
        encoding="utf8",
    )
    write_report()
    print_summary(args.suite, args.version, metrics)
    print(f"  saved {results_file} and rebuilt REPORT.md")


if __name__ == "__main__":
    main()
