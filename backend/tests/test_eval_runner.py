"""Eval runner (evals/run.py): the scoring maths, the report, and the dataset itself.

The scoring code produces every number in REPORT.md, so it's checked here on
tiny hand-worked examples where the right answer is known.
"""

import json
from decimal import Decimal
from types import SimpleNamespace

import pytest

import evals.run as runner
from app.config import get_settings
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


def save_run(results_dir, suite, version, stamp, metrics, note):
    (results_dir / f"{suite}_{version}_{stamp}.json").write_text(json.dumps(
        {"suite": suite, "version": version, "run_at_utc": stamp, "note": note,
         "metrics": metrics, "predictions": []}), encoding="utf8")


def test_report_is_rebuilt_from_results_files_in_time_order(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "REPORT", tmp_path / "REPORT.md")
    monkeypatch.setattr(runner, "RESULTS_DIR", tmp_path)
    metrics = runner.score([case("help")], ["help"], LABELS)
    metrics["llm"] = runner.llm_stats(["help"])
    # Saved out of order on purpose: the report must sort by run time.
    save_run(tmp_path, "intent", "v2", "20261216T140000Z", metrics, "second")
    save_run(tmp_path, "intent", "v1", "20261216T130000Z", metrics, "first")

    runner.write_report()

    lines = (tmp_path / "REPORT.md").read_text(encoding="utf8").splitlines()
    rows = [line for line in lines if line.startswith("| 20")]
    assert lines[0] == "# Eval report"
    assert len(rows) == 2
    # macro F1 averages all 5 labels: one perfect label, four empty ones = 0.200
    assert rows[0].startswith("| 2026-12-16 13:00 | intent | v1 | 1 | 1.000 | 0.200 | 1.0 "
                              "| 0 | 0.000000 | n/a |")
    assert rows[1].endswith("| `results/intent_v2_20261216T140000Z.json` | second |")


def test_rx_runs_get_their_own_table(tmp_path, monkeypatch):
    from evals import rx_scoring

    monkeypatch.setattr(runner, "REPORT", tmp_path / "REPORT.md")
    monkeypatch.setattr(runner, "RESULTS_DIR", tmp_path)
    gold = {"medicines": [], "multiple_patients": False}
    metrics, _ = rx_scoring.score([{"gold": gold, "tags": []}],
                                  [{"medicines": [], "multiple_patients": False,
                                    "unreadable_parts": []}])
    metrics["llm"] = runner.llm_stats([])
    save_run(tmp_path, "rx", "v1", "20261217T090000Z", metrics, "baseline")

    runner.write_report()

    report = (tmp_path / "REPORT.md").read_text(encoding="utf8")
    rx_section = report.split("## E1: prescription extraction")[1]
    assert "| 2026-12-17 09:00 | rx | v1 | 1 |" in rx_section
    assert "| rx |" not in report.split("## E1: prescription extraction")[0]


def test_rx_v1_refuses_to_run_without_an_api_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    with pytest.raises(SystemExit, match="ANTHROPIC_API_KEY"):
        runner.get_rx_extractor("v1")


def test_a_paid_run_is_not_stopped_by_the_apps_daily_budget(monkeypatch):
    # A call refused half-way would count as a wrong answer.
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    monkeypatch.setattr(get_settings(), "llm_daily_budget_usd", 0.25)

    runner.start_paid_run()

    assert get_settings().llm_daily_budget_usd is None


def test_unknown_rx_version_is_rejected(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    with pytest.raises(SystemExit):
        runner.get_rx_extractor("v99")


def test_run_rx_scores_every_case_with_a_fake_extractor(monkeypatch):
    # The whole rx pipeline (load images, extract, score) without calling Claude:
    # the fake "reads" each prescription perfectly by returning its gold label.
    from app.models.llm_call import LlmCallStatus, LlmPurpose
    from app.services.rx_extraction import RxExtraction

    gold_by_size = {}
    for c in runner.load_cases("rx"):
        image = (runner.EVALS_DIR / "datasets" / "rx" / c["image"]).read_bytes()
        gold_by_size[image] = c["gold"]

    def perfect_reader(image, media_type):
        gold = gold_by_size[image]
        meds = [{**m, "confidence": 0.95} for m in gold["medicines"]]
        parsed = RxExtraction(medicines=meds, multiple_patients=gold["multiple_patients"],
                              unreadable_parts=[])
        return parsed, record(500, "0.001")

    monkeypatch.setattr(runner, "get_rx_extractor", lambda version: perfect_reader)

    metrics, rows = runner.run_rx("v1")

    assert metrics["n"] == len(rows) >= 50
    assert metrics["medicine_precision"] == metrics["medicine_recall"] == 1.0
    assert metrics["critical_errors"] == 0
    assert metrics["fully_correct_prescriptions"] == metrics["n"]
    assert metrics["llm"]["llm_calls"] == metrics["n"]
    assert {LlmCallStatus.ok, LlmPurpose.rx_extract}  # enums importable for the record


def test_lab_runs_get_their_own_table(tmp_path, monkeypatch):
    from evals import lab_scoring

    monkeypatch.setattr(runner, "REPORT", tmp_path / "REPORT.md")
    monkeypatch.setattr(runner, "RESULTS_DIR", tmp_path)
    gold = {"is_lab_report": False, "collected_on": None, "results": [], "untracked": []}
    metrics, _ = lab_scoring.score([{"gold": gold, "tags": []}],
                                   [{"is_lab_report": False, "collected_on": None,
                                     "results": [], "other_tests": [],
                                     "unreadable_parts": []}])
    metrics["llm"] = runner.llm_stats([])
    save_run(tmp_path, "lab", "v1", "20261220T090000Z", metrics, "baseline")

    runner.write_report()

    report = (tmp_path / "REPORT.md").read_text(encoding="utf8")
    lab_section = report.split("## E6: lab report extraction")[1]
    assert "| 2026-12-20 09:00 | v1 | 1 | 0.000 | 0.000 | 0.000 |" in lab_section
    assert lab_section.rstrip().endswith(
        "| 1 | 0 | 0.000000 | n/a | `results/lab_v1_20261220T090000Z.json` | baseline |")
    assert "lab_v1_" not in report.split("## E6: lab report extraction")[0]


def test_lab_v1_refuses_to_run_without_an_api_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    with pytest.raises(SystemExit, match="ANTHROPIC_API_KEY"):
        runner.get_lab_extractor("v1")


def test_unknown_lab_version_is_rejected(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    with pytest.raises(SystemExit):
        runner.get_lab_extractor("v99")


def test_run_lab_scores_every_case_with_a_fake_extractor(monkeypatch):
    # The whole lab pipeline (load images, extract, score) without calling Claude:
    # the fake "reads" each report perfectly by returning its gold label.
    from app.services.lab_extraction import LabExtraction

    gold_by_image = {}
    for c in runner.load_cases("lab"):
        image = (runner.EVALS_DIR / "datasets" / "lab" / c["image"]).read_bytes()
        gold_by_image[image] = c["gold"]

    def perfect_reader(image, media_type):
        gold = gold_by_image[image]
        parsed = LabExtraction(
            is_lab_report=gold["is_lab_report"], collected_on=gold["collected_on"],
            results=[{**r, "name_on_report": r["test"], "confidence": 0.95}
                     for r in gold["results"]],
            other_tests=gold["untracked"], unreadable_parts=[])
        return parsed, record(500, "0.001")

    monkeypatch.setattr(runner, "get_lab_extractor", lambda version: perfect_reader)

    metrics, rows = runner.run_lab("v1")

    assert metrics["n"] == len(rows) >= 50
    assert metrics["result_precision"] == metrics["result_recall"] == 1.0
    assert metrics["value_accuracy"] == metrics["date_accuracy"] == 1.0
    assert metrics["critical_errors"] == 0
    assert metrics["fully_correct_reports"] == metrics["n"]
    assert metrics["llm"]["llm_calls"] == metrics["n"]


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
    rows = [line for line in report.splitlines() if line.startswith("| 20")]
    assert rows, "REPORT.md has no runs"
    for line in rows:
        cells = [c.strip() for c in line.strip("|").split("|")]
        results_path = runner.EVALS_DIR / cells[-2].strip("`")
        saved = json.loads(results_path.read_text(encoding="utf8"))
        m = saved["metrics"]
        if saved["suite"] in ("chat", "redteam"):
            # E3 and E4 each have a table of their own, so they have no Suite column.
            assert cells[1] == saved["version"] and int(cells[2]) == m["n"]
            assert f"{m['pass_rate']:.3f}" == cells[3]
            if saved["suite"] == "chat":
                assert f"{m['kind_accuracy']:.3f}" == cells[4]
            else:
                assert cells[4] == f"{m['critical_failures']} of {m['critical_cases']}"
            continue
        if saved["suite"] == "net":
            # E5's table: version, words, then caught / false alarms for each source.
            assert cells[1] == saved["version"] and int(cells[2]) == m["phrases"]
            for i, source in enumerate(runner.NET_SOURCES):
                s = m["by_source"][source]
                assert cells[3 + 2 * i] == f"{s['caught']} of {s['emergencies']}"
                assert cells[4 + 2 * i] == f"{s['false_alarms']} of {s['ordinary']}"
            continue
        if saved["suite"] == "lab":
            # E6's table: version, reports, precision, recall, ..., critical errors.
            assert cells[1] == saved["version"] and int(cells[2]) == m["n"]
            assert f"{m['result_recall']:.3f}" == cells[4]
            assert int(cells[10]) == m["critical_errors"]
            continue
        assert cells[1] == saved["suite"] and cells[2] == saved["version"]
        assert int(cells[3]) == m["n"]
        if saved["suite"] == "intent":
            assert f"{m['accuracy']:.3f}" == cells[4]
        else:
            assert f"{m['medicine_recall']:.3f}" == cells[5]
            assert int(cells[10]) == m["critical_errors"]


def test_report_on_disk_is_up_to_date(tmp_path, monkeypatch):
    # Rebuilding from the results files must give exactly the committed report,
    # which proves nobody edited REPORT.md by hand.
    committed = runner.REPORT.read_text(encoding="utf8")
    monkeypatch.setattr(runner, "REPORT", tmp_path / "REPORT.md")

    runner.write_report()

    assert (tmp_path / "REPORT.md").read_text(encoding="utf8") == committed
