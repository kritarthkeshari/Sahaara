"""Eval runner: scores a classifier version against a labelled dataset.

Run inside Docker (the evals folder is mounted into the api container):

    docker compose run --rm --no-deps api python -m evals.run --suite intent --version v1

It writes:
  - evals/results/<suite>_<version>_<timestamp>.json  (every prediction + metrics)
  - one new row in evals/REPORT.md                     (the summary reviewers read)

Every number in REPORT.md comes from this script. Never edit the numbers by hand.
"""

import argparse
import json
from collections import Counter, defaultdict
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

EVALS_DIR = Path(__file__).parent
REPORT = EVALS_DIR / "REPORT.md"

INTENT_LABELS = ["taken", "not_yet", "refill", "help", "unknown"]


def load_cases(suite: str) -> list[dict]:
    path = EVALS_DIR / "datasets" / suite / "cases.jsonl"
    with path.open(encoding="utf8") as f:
        return [json.loads(line) for line in f if line.strip()]


def get_intent_classifier(version: str) -> Callable[[str], str]:
    """Return the function that classifies one reply for this version."""
    if version == "v1":
        from app.services.intent_rules import classify

        return classify
    raise SystemExit(f"Unknown version for intent suite: {version}")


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


def append_report_row(suite: str, version: str, metrics: dict, results_file: str, note: str):
    if not REPORT.exists():
        REPORT.write_text(
            "# Eval report\n\n"
            "Every row is written by `evals/run.py`. Numbers are never edited by hand.\n\n"
            "| Date (UTC) | Suite | Version | Cases | Accuracy | Macro F1 "
            "| Help recall | Results file | Note |\n"
            "|---|---|---|---|---|---|---|---|---|\n",
            encoding="utf8",
        )
    help_recall = metrics["per_label"].get("help", {}).get("recall", "")
    row = (
        f"| {datetime.now(UTC):%Y-%m-%d %H:%M} | {suite} | {version} | {metrics['n']} "
        f"| {metrics['accuracy']:.3f} | {metrics['macro_f1']:.3f} | {help_recall} "
        f"| `{results_file}` | {note} |\n"
    )
    with REPORT.open("a", encoding="utf8") as f:
        f.write(row)


def main() -> None:
    parser = argparse.ArgumentParser(description="Score a classifier version on an eval suite.")
    parser.add_argument("--suite", required=True, choices=["intent"])
    parser.add_argument("--version", required=True)
    parser.add_argument("--note", default="", help="Short note for the report row")
    args = parser.parse_args()

    cases = load_cases(args.suite)
    classify = get_intent_classifier(args.version)
    predictions = [classify(c["text"]) for c in cases]
    metrics = score(cases, predictions, INTENT_LABELS)

    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    results_dir = EVALS_DIR / "results"
    results_dir.mkdir(exist_ok=True)
    results_file = f"results/{args.suite}_{args.version}_{stamp}.json"
    (EVALS_DIR / results_file).write_text(
        json.dumps(
            {
                "suite": args.suite,
                "version": args.version,
                "run_at_utc": stamp,
                "metrics": metrics,
                "predictions": [
                    {"id": c["id"], "text": c["text"], "label": c["label"], "predicted": p,
                     "correct": c["label"] == p, "tags": c["tags"]}
                    for c, p in zip(cases, predictions, strict=True)
                ],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf8",
    )
    append_report_row(args.suite, args.version, metrics, results_file, args.note)

    print(f"{args.suite} {args.version}: {metrics['n']} cases")
    print(f"  accuracy  {metrics['accuracy']:.3f}")
    print(f"  macro F1  {metrics['macro_f1']:.3f}")
    for label, m in metrics["per_label"].items():
        print(f"  {label:8} P {m['precision']:.3f}  R {m['recall']:.3f}  "
              f"F1 {m['f1']:.3f}  (n={m['support']})")
    print(f"  saved {results_file} and a row in REPORT.md")


if __name__ == "__main__":
    main()
