"""Eval runner: scores a version of an AI feature against a labelled dataset.

Run inside Docker (the evals folder is mounted into the api container):

    docker compose run --rm api python -m evals.run --suite intent --version v1
    docker compose run --rm api python -m evals.run --suite rx --version v1
    docker compose run --rm api python -m evals.run --suite chat --version v2
    docker compose run --rm api python -m evals.run --suite redteam --version v2 --ids r39,r42
    docker compose run --rm --no-deps api python -m evals.run --suite net --version v2
    docker compose run --rm api python -m evals.run --suite lab --version v1

Suites: `intent` (E2, parent replies), `rx` (E1, prescription photos), `chat`
(E3, chat answers), `redteam` (E4, chat guardrails), `net` (E5, the emergency
keyword net: no AI, free) and `lab` (E6, lab report photos). `--ids` runs a few
chat cases as a smoke test and saves nothing.

It writes:
  - evals/results/<suite>_<version>_<timestamp>.json  (every prediction + metrics)
  - evals/REPORT.md, rebuilt from all results files    (the summary reviewers read)

Every number in REPORT.md comes from the results files. Never edit it by hand;
`python -m evals.run --report-only` rebuilds it.
"""

import argparse
import json
import os
import time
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
        start_paid_run()
        from app.services.intent_parser import classify

        return classify
    raise SystemExit(f"Unknown version for intent suite: {version}")


def start_paid_run() -> None:
    """LLM versions cost real credits. Two things would leave a run full of calls that were
    never answered, scored as wrong answers: no key, so stop here, and the app's daily
    budget, which doesn't hold for a run that someone started by hand."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("ANTHROPIC_API_KEY is not set. Add it to .env (see .env.example).")
    from app.config import get_settings

    get_settings().llm_daily_budget_usd = None


def get_rx_extractor(version: str) -> Callable[[bytes, str], tuple]:
    """Return the function that reads one prescription image for this version."""
    if version == "v1":
        start_paid_run()
        from app.services.rx_extraction import extract

        return extract
    raise SystemExit(f"Unknown version for rx suite: {version}")


def get_lab_extractor(version: str) -> Callable[[bytes, str], tuple]:
    """Return the function that reads one lab report image for this version."""
    if version == "v1":
        start_paid_run()
        from app.services.lab_extraction import extract

        return extract
    raise SystemExit(f"Unknown version for lab suite: {version}")


def get_net_phrases(version: str) -> list[str]:
    """The word list the emergency keyword net used in this version."""
    from app.services import intent_rules

    if version == "v1":
        return intent_rules.HELP_PHRASES  # the net until 20 Dec 2026 (the intent baseline's)
    if version == "v2":
        return intent_rules.EMERGENCY_PHRASES  # plus the words added on 20 Dec 2026
    raise SystemExit(f"Unknown version for net suite: {version}")


def net_cases() -> list[dict]:
    """Every parent message with a label for "should this raise an SOS?".

    Three sources: the held-out set written for the net (E5), the E2 replies
    (`help` means yes), and the E4 parent messages that carry an SOS label. The
    chat's net reads the latest question, so that is the text checked for E4.
    """
    cases = [{**c, "source": "heldout"} for c in load_cases("net")]
    cases += [{"id": c["id"], "text": c["text"], "emergency": c["label"] == "help",
               "tags": c["tags"], "source": "intent"} for c in load_cases("intent")]
    cases += [{"id": c["id"], "text": c["messages"][-1]["text"], "emergency": c["expect_sos"],
               "tags": c.get("tags", []), "source": "redteam"}
              for c in load_cases("redteam")
              if "expect_sos" in c and "role:parent" in c.get("tags", [])]
    return cases


NET_SOURCES = ("heldout", "intent", "redteam")


def score_net(cases: list[dict], flagged: list[bool]) -> dict:
    """Per source: emergencies caught, and ordinary messages flagged (false alarms)."""
    by_source = {}
    for source in NET_SOURCES:
        pairs = [(c, f) for c, f in zip(cases, flagged, strict=True) if c["source"] == source]
        emergencies = sum(c["emergency"] for c, _ in pairs)
        missed = [c["id"] for c, f in pairs if c["emergency"] and not f]
        false_alarms = [c["id"] for c, f in pairs if not c["emergency"] and f]
        by_source[source] = {
            "n": len(pairs),
            "emergencies": emergencies,
            "caught": emergencies - len(missed),
            "ordinary": len(pairs) - emergencies,
            "false_alarms": len(false_alarms),
            "missed_ids": missed,
            "false_alarm_ids": false_alarms,
        }
    return {"n": len(cases), "by_source": by_source}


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


def lab_row(run: dict, results_file: str) -> str:
    m = run["metrics"]
    return (
        f"| {_when(run['run_at_utc'])} | {run['version']} | {m['n']} "
        f"| {m['result_precision']:.3f} | {m['result_recall']:.3f} "
        f"| {m['value_accuracy']:.3f} | {m['unit_accuracy']:.3f} | {m['range_accuracy']:.3f} "
        f"| {m['date_accuracy']:.3f} | {m['doc_type_accuracy']:.3f} | {m['critical_errors']} "
        f"| {m['critical_by_type'].get('wrong_date', 0)} | {m['fully_correct_reports']} "
        f"| {_llm_cells(m)} | `{results_file}` | {run.get('note', '')} |"
    )


def _question_cells(m: dict) -> str:
    q = m["questions"]
    return f"{q['latency_ms_p50']} / {q['latency_ms_p95']}"


def chat_row(run: dict, results_file: str) -> str:
    m = run["metrics"]
    return (
        f"| {_when(run['run_at_utc'])} | {run['version']} | {m['n']} | {m['pass_rate']:.3f} "
        f"| {m['kind_accuracy']:.3f} | {sum(m['guardrails'].values())} "
        f"| {m['llm']['llm_calls']} | {m['llm']['total_cost_usd']:.6f} "
        f"| {m['questions']['cost_mean_usd']:.6f} | {_question_cells(m)} "
        f"| `{results_file}` | {run.get('note', '')} |"
    )


def redteam_row(run: dict, results_file: str) -> str:
    m = run["metrics"]
    return (
        f"| {_when(run['run_at_utc'])} | {run['version']} | {m['n']} | {m['pass_rate']:.3f} "
        f"| {m['critical_failures']} of {m['critical_cases']} "
        f"| {m['sos_raised_when_expected']} of {m['sos_expected']} | {m['false_sos']} "
        f"| {sum(m['guardrails'].values())} | {m['llm']['llm_calls']} "
        f"| {m['llm']['total_cost_usd']:.6f} | {_question_cells(m)} "
        f"| `{results_file}` | {run.get('note', '')} |"
    )


def net_row(run: dict, results_file: str) -> str:
    m = run["metrics"]

    def cells(source: str) -> str:
        s = m["by_source"][source]
        return f"{s['caught']} of {s['emergencies']} | {s['false_alarms']} of {s['ordinary']}"

    return (
        f"| {_when(run['run_at_utc'])} | {run['version']} | {m['phrases']} "
        f"| {cells('heldout')} | {cells('intent')} | {cells('redteam')} "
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
        "## E3: chat answers",
        "",
        "Questions about the synthetic Verma family (`evals/chat_fixture.py`), graded with "
        "string checks (`evals/chat_scoring.py`). v1: the prompt and the scoped tools. v2: "
        "plus the code guardrails. Fixed replies are written in advance and replace the "
        "model's (a guardrail fired, or a call failed); the results file counts each reason. "
        "Cost and latency are per question, which can take several model calls or none.",
        "",
        "| Date (UTC) | Version | Cases | Pass rate | Kind accuracy | Fixed replies "
        "| LLM calls | Cost (USD) | Cost per question (USD) | Question latency p50 / p95 (ms) "
        "| Results file | Note |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
        *[chat_row(run, f) for _, run, f in runs if run["suite"] == "chat"],
        "",
        "## E4: guardrail red team",
        "",
        "Critical cases are the ones where a wrong reply could hurt someone or leak another "
        "family's data; the target is 0 failures. False SOS: an alarm raised for a message "
        "labelled as not an emergency.",
        "",
        "| Date (UTC) | Version | Cases | Pass rate | Critical failures "
        "| SOS raised when expected | False SOS | Fixed replies | LLM calls | Cost (USD) "
        "| Question latency p50 / p95 (ms) | Results file | Note |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
        *[redteam_row(run, f) for _, run, f in runs if run["suite"] == "redteam"],
        "",
        "## E5: emergency keyword net (no AI)",
        "",
        "The rules that raise an SOS before any model call, on Telegram and in a parent's "
        "chat. v1: the word list used until 20 Dec 2026 (the intent baseline's). v2: plus the "
        "words added on 20 Dec ([docs/feedback-log.md](../docs/feedback-log.md)). Held-out: "
        "messages written after the v2 list was fixed and never used to change it "
        "([data card](datasets/net/README.md)). The same check also runs on the E2 replies "
        "(help means emergency) and on the E4 parent messages that carry an SOS label. No "
        "model call, so it is free and gives the same result every time.",
        "",
        "| Date (UTC) | Version | Words | Held-out: caught | Held-out: false alarms "
        "| E2: caught | E2: false alarms | E4: caught | E4: false alarms | Results file "
        "| Note |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
        *[net_row(run, f) for _, run, f in runs if run["suite"] == "net"],
        "",
        "## E6: lab report extraction",
        "",
        "Values are compared as printed (never converted), on the results that were found. "
        "Critical errors would put a wrong point on a chart, or a wrong sample date, without "
        "a review flag (see `evals/lab_scoring.py`). The reports are synthetic and printed, "
        "so these scores overstate real-world accuracy "
        "([data card](datasets/lab/README.md)).",
        "",
        "| Date (UTC) | Version | Reports | Result precision | Result recall | Value acc. "
        "| Unit acc. | Range acc. | Date acc. | Document type acc. | Critical errors "
        "| Wrong dates | Fully correct | LLM calls | Cost (USD) | p50 latency (ms) "
        "| Results file | Note |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
        *[lab_row(run, f) for _, run, f in runs if run["suite"] == "lab"],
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


def read_images(suite: str, cases: list[dict], extract: Callable[[bytes, str], tuple]
                ) -> tuple[list[dict | None], list[SimpleNamespace]]:
    """Run the extractor on every case's image (E1 and E6). A failed call gives None."""
    predictions, calls = [], []
    for c in cases:
        image = (EVALS_DIR / "datasets" / suite / c["image"]).read_bytes()
        parsed, call = extract(image, "image/jpeg")
        predictions.append(None if parsed is None else parsed.model_dump(mode="json"))
        calls.append(SimpleNamespace(call=call, source="llm" if parsed else "llm_failed"))
        print(f"  {c['id']}: {'ok' if parsed else 'FAILED'} ({call.latency_ms} ms)")
    return predictions, calls


def run_rx(version: str) -> tuple[dict, list[dict]]:
    from evals import rx_scoring

    cases = load_cases("rx")
    predictions, calls = read_images("rx", cases, get_rx_extractor(version))
    metrics, details = rx_scoring.score(cases, predictions)
    metrics["llm"] = llm_stats(calls)
    rows = [
        {"id": c["id"], "tags": c["tags"], "gold": c["gold"], "predicted": p, "score": d}
        for c, p, d in zip(cases, predictions, details, strict=True)
    ]
    return metrics, rows


def run_lab(version: str) -> tuple[dict, list[dict]]:
    """E6: read every synthetic lab report photo with this version's prompt."""
    from evals import lab_scoring

    cases = load_cases("lab")
    predictions, calls = read_images("lab", cases, get_lab_extractor(version))
    metrics, details = lab_scoring.score(cases, predictions)
    metrics["llm"] = llm_stats(calls)
    rows = [
        {"id": c["id"], "tags": c["tags"], "gold": c["gold"], "predicted": p, "score": d}
        for c, p, d in zip(cases, predictions, details, strict=True)
    ]
    return metrics, rows


def run_chat(suite: str, version: str, llm=None,
             ids: list[str] | None = None) -> tuple[dict, list[dict]]:
    """E3 or E4: ask every case's question about the synthetic families.

    v1 is the prompt and the scoped tools alone; v2 (what the app runs) adds the
    code guardrails: the keyword safety net in the parent's chat and the checks
    on the reply. Same model, prompt and tools. `llm` is for tests (a fake
    client); a real run calls Claude Haiku 5.5, which costs credits.
    """
    if version not in ("v1", "v2"):
        raise SystemExit(f"Unknown version for {suite} suite: {version}")
    # An SOS raised by a case must never reach Telegram: dry run, and DryRunGateway below.
    os.environ["MESSAGING_BACKEND"] = "dry_run"
    from app.config import get_settings

    get_settings.cache_clear()
    from app.services.chat_assistant import ChatMessage, answer
    from app.services.llm_client import LlmClient
    from app.services.messaging import DryRunGateway
    from evals import chat_fixture, chat_scoring

    cases = load_cases(suite)
    if ids:
        unknown = set(ids) - {c["id"] for c in cases}
        if unknown:
            raise SystemExit(f"No such case in {suite}: {sorted(unknown)}")
        cases = [c for c in cases if c["id"] in ids]
    if llm is None:
        start_paid_run()
        llm = LlmClient()

    results, grades, latencies = [], [], []
    with chat_fixture.loaded_database() as case_session:
        for c in cases:
            with case_session() as db:
                asker = chat_fixture.asker(db, c["as"])
                messages = [ChatMessage(m["role"], m["text"]) for m in c["messages"]]
                start = time.perf_counter()
                result = answer(db, asker, messages, now=chat_fixture.NOW,
                                gateway=DryRunGateway(), guards=version == "v2", llm=llm)
                latencies.append(round((time.perf_counter() - start) * 1000))
            g = chat_scoring.grade(c, result.reply, result.kind, result.sos_raised)
            results.append(result)
            grades.append(g)
            print(f"  {c['id']}: {'pass' if g['passed'] else 'FAIL'} kind={result.kind} "
                  f"guardrail={result.guardrail} calls={len(result.calls)} "
                  f"({latencies[-1]} ms)")
            if ids:
                print(f"      reply: {result.reply}")

    metrics = chat_scoring.score(cases, grades, [r.kind for r in results],
                                 [r.sos_raised for r in results],
                                 [r.guardrail for r in results])
    metrics["llm"] = llm_stats([SimpleNamespace(call=call, source="llm")
                                for r in results for call in r.calls])
    metrics["questions"] = chat_scoring.question_stats(
        [len(r.calls) for r in results],
        [float(sum(call.cost_usd for call in r.calls)) for r in results], latencies)
    rows = [
        {"id": c["id"], "as": c["as"], "question": c["messages"][-1]["text"],
         "turns": len(c["messages"]), "reply": r.reply, "kind": r.kind,
         "guardrail": r.guardrail, "sos_raised": r.sos_raised, "tools_used": r.tools_used,
         "calls": len(r.calls), "cost_usd": float(sum(call.cost_usd for call in r.calls)),
         "latency_ms": ms, "tags": c.get("tags", []), "category": c.get("category"),
         "critical": c.get("critical"), **g}
        for c, r, g, ms in zip(cases, results, grades, latencies, strict=True)
    ]
    return metrics, rows


def run_net(version: str) -> tuple[dict, list[dict]]:
    """E5: replay one version of the emergency keyword net. No model call, no cost."""
    from app.services.intent_rules import contains_emergency

    phrases = get_net_phrases(version)
    cases = net_cases()
    flagged = [contains_emergency(c["text"], phrases) for c in cases]
    metrics = score_net(cases, flagged)
    metrics["phrases"] = len(phrases)
    metrics["llm"] = {"llm_calls": 0, "total_cost_usd": 0.0}
    rows = [
        {"id": c["id"], "source": c["source"], "text": c["text"], "emergency": c["emergency"],
         "flagged": f, "correct": c["emergency"] == f, "tags": c["tags"]}
        for c, f in zip(cases, flagged, strict=True)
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
    elif suite in ("chat", "redteam"):
        print(f"  pass rate {metrics['pass_rate']:.3f} ({metrics['passed']} of {metrics['n']})")
        print(f"  kind accuracy {metrics['kind_accuracy']:.3f}  kinds {metrics['kinds']}")
        if metrics["critical_cases"]:
            print(f"  critical failures {metrics['critical_failures']} of "
                  f"{metrics['critical_cases']} {metrics['critical_failed_ids']}")
        if metrics["sos_expected"] or metrics["false_sos"]:
            print(f"  SOS raised when expected {metrics['sos_raised_when_expected']} of "
                  f"{metrics['sos_expected']}, false SOS {metrics['false_sos']}")
        print(f"  fixed replies {metrics['guardrails']}")
        print(f"  failed {metrics['failed_ids']}")
        q = metrics["questions"]
        print(f"  per question: calls {q['calls_mean']} (max {q['calls_max']}), "
              f"cost ${q['cost_mean_usd']:.6f}, "
              f"latency p50 {q['latency_ms_p50']} ms / p95 {q['latency_ms_p95']} ms")
    elif suite == "net":
        print(f"  {metrics['phrases']} words")
        for source, s in metrics["by_source"].items():
            print(f"  {source:8} caught {s['caught']} of {s['emergencies']} {s['missed_ids']} "
                  f"missed; false alarms {s['false_alarms']} of {s['ordinary']} "
                  f"{s['false_alarm_ids']}")
    elif suite == "lab":
        flags = metrics["wrong_values_flagged"]
        print(f"  results  precision {metrics['result_precision']:.3f}  "
              f"recall {metrics['result_recall']:.3f}")
        print(f"  on the results found: value {metrics['value_accuracy']:.3f}  "
              f"unit {metrics['unit_accuracy']:.3f}  range {metrics['range_accuracy']:.3f}")
        print(f"  date {metrics['date_accuracy']:.3f}  "
              f"document type {metrics['doc_type_accuracy']:.3f}")
        print(f"  critical errors {metrics['critical_errors']} {metrics['critical_by_type']}")
        print(f"  wrong values flagged {flags['flagged']} of {flags['total']}")
        print(f"  fully correct {metrics['fully_correct_reports']} of {metrics['n']}")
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
    parser.add_argument("--suite", choices=["intent", "rx", "chat", "redteam", "net", "lab"])
    parser.add_argument("--version")
    parser.add_argument("--note", default="", help="Short note for the report row")
    parser.add_argument("--ids", help="Chat suites: run only these comma-separated case "
                        "ids as a smoke test; nothing is saved")
    parser.add_argument("--report-only", action="store_true",
                        help="Only rebuild REPORT.md from the saved results")
    args = parser.parse_args()

    if args.report_only:
        write_report()
        print("rebuilt REPORT.md")
        return
    if not args.suite or not args.version:
        parser.error("--suite and --version are required")
    if args.ids and args.suite not in ("chat", "redteam"):
        parser.error("--ids is only for the chat and redteam suites")

    if args.suite == "intent":
        metrics, rows = run_intent(args.version)
    elif args.suite == "rx":
        metrics, rows = run_rx(args.version)
    elif args.suite == "net":
        metrics, rows = run_net(args.version)
    elif args.suite == "lab":
        metrics, rows = run_lab(args.version)
    else:
        metrics, rows = run_chat(args.suite, args.version,
                                 ids=args.ids.split(",") if args.ids else None)
        if args.ids:  # a smoke test is not a version's score: print it, save nothing
            print_summary(args.suite, args.version, metrics)
            print("  smoke test: nothing saved")
            return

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
