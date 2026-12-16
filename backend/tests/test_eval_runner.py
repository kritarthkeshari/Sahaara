"""Eval runner (evals/run.py): the scoring maths, the report, and the dataset itself.

The scoring code produces every number in REPORT.md, so it's checked here on
tiny hand-worked examples where the right answer is known.
"""

import json
from decimal import Decimal
from types import SimpleNamespace

import pytest

import evals.run as runner
from app.models.llm_call import LlmCallStatus, LlmPurpose
from app.services.llm_client import CallRecord

LABELS = ["taken", "not_yet", "refill", "help", "unknown"]


def case(label, tags=("source:synthetic",)):
    return {"id": "x", "text": "t", "label": label, "tags": list(tags)}


def test_score_on_a_hand_worked_example():
    cases = [case("taken"), case("taken"), case("help", ["typo"]), case("not_yet", ["typo"])]
    predictions = ["taken", "not_yet", "help", "not_yet"]

    m = runner.score(cases, predictions, LABELS)

    assert m["n"] == 4
    assert m["accuracy"] == 0.75
    # taken: 1 of 2 found (recall 0.5), never wrongly predicted (precision 1.0)
    assert m["per_label"]["taken"] == {"support": 2, "precision": 1.0, "recall": 0.5,
                                       "f1": 0.667}
    # not_yet: 1 right, 1 false positive
    assert m["per_label"]["not_yet"]["precision"] == 0.5
    assert m["per_label"]["not_yet"]["recall"] == 1.0
    assert m["confusion"]["taken"] == {"taken": 1, "not_yet": 1}
    assert m["per_tag"]["typo"] == {"correct": 2, "total": 2, "accuracy": 1.0}


def test_labels_with_no_cases_or_predictions_score_zero_without_crashing():
    m = runner.score([case("taken")], ["taken"], LABELS)

    assert m["per_label"]["refill"] == {"support": 0, "precision": 0.0, "recall": 0.0,
                                        "f1": 0.0}
    assert m["accuracy"] == 1.0


def record(latency_ms, cost, status=LlmCallStatus.ok):
    return CallRecord(
        purpose=LlmPurpose.intent_classify, model="claude-haiku-5-5", prompt_version="t",
        status=status, latency_ms=latency_ms, input_tokens=100, output_tokens=10,
        cost_usd=Decimal(cost),
    )


def test_llm_stats_sums_cost_tokens_and_latency():
    results = [
        SimpleNamespace(source="safety_net", call=None),
        SimpleNamespace(source="llm", call=record(100, "0.0001")),
        SimpleNamespace(source="llm", call=record(300, "0.0002")),
        SimpleNamespace(source="llm_failed", call=record(200, "0", LlmCallStatus.api_error)),
    ]

    stats = runner.llm_stats(results)

    assert stats["llm_calls"] == 3  # the safety-net answer made no call
    assert stats["failed_calls"] == 1
    assert stats["total_cost_usd"] == pytest.approx(0.0003)
    assert (stats["input_tokens"], stats["output_tokens"]) == (300, 30)
    assert stats["latency_ms_p50"] == 200
    assert stats["sources"] == {"safety_net": 1, "llm": 2, "llm_failed": 1}


def test_llm_stats_for_rules_only_version():
    stats = runner.llm_stats(["taken", "help"])

    assert stats["llm_calls"] == 0
    assert stats["total_cost_usd"] == 0.0


def test_report_gets_a_header_then_one_row_per_run(tmp_path, monkeypatch):
    report = tmp_path / "REPORT.md"
    monkeypatch.setattr(runner, "REPORT", report)
    metrics = runner.score([case("help")], ["help"], LABELS)
    metrics["llm"] = runner.llm_stats(["help"])

    runner.append_report_row("intent", "v1", metrics, "results/a.json", "first")
    runner.append_report_row("intent", "v1", metrics, "results/b.json", "second")

    lines = report.read_text(encoding="utf8").splitlines()
    rows = [line for line in lines if line.startswith("| 20")]
    assert lines[0] == "# Eval report"
    assert len(rows) == 2
    # macro F1 averages all 5 labels: one perfect label, four empty ones = 0.200
    assert "| intent | v1 | 1 | 1.000 | 0.200 | 1.0 | 0 | 0.000000 | n/a |" in rows[0]
    assert rows[1].endswith("| `results/b.json` | second |")


def test_v2_refuses_to_run_without_an_api_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    with pytest.raises(SystemExit, match="ANTHROPIC_API_KEY"):
        runner.get_intent_classifier("v2")


def test_unknown_version_is_rejected():
    with pytest.raises(SystemExit):
        runner.get_intent_classifier("v99")


def test_v1_classifier_is_the_keyword_rules():
    assert runner.get_intent_classifier("v1")("chakkar aa raha hai") == "help"


# --- The dataset itself (requirements 2 and 5) --------------------------------

def test_intent_dataset_is_large_valid_and_synthetic():
    cases = runner.load_cases("intent")

    assert len(cases) >= 50
    assert {c["label"] for c in cases} == set(LABELS)  # every label is represented
    assert len({c["id"] for c in cases}) == len(cases)  # ids are unique
    assert len({c["text"].strip().lower() for c in cases}) == len(cases)  # no duplicates
    for c in cases:
        assert c["label"] in LABELS
        assert c["text"].strip()
        assert "source:synthetic" in c["tags"]  # no real data in the repo


def test_saved_results_files_match_the_report():
    # Every row in REPORT.md points to a results file that exists and agrees.
    report = runner.REPORT.read_text(encoding="utf8")
    for line in report.splitlines():
        if not line.startswith("| 20"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        results_path = runner.EVALS_DIR / cells[-2].strip("`")
        saved = json.loads(results_path.read_text(encoding="utf8"))
        assert f"{saved['metrics']['accuracy']:.3f}" == cells[4]
        assert int(cells[3]) == saved["metrics"]["n"]
