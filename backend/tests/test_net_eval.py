"""The `net` eval suite (E5): the emergency keyword net, replayed per version.

The suite makes no model call, so these tests run the real thing on the real
datasets. They pin down what the numbers in REPORT.md depend on: which word list
each version uses, which messages are checked, and how catches and false alarms
are counted.
"""

import pytest

import evals.run as runner
from app.services import intent_rules


def test_heldout_cases_are_well_formed():
    cases = runner.load_cases("net")
    ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids))
    for c in cases:
        assert c["id"].startswith("net-")
        assert c["text"].strip()
        assert isinstance(c["emergency"], bool)
        assert {"en", "roman_hi", "devanagari"} & set(c["tags"])
        assert "source:synthetic" in c["tags"]  # no real data in the repo
    # Both answers are represented, or recall or false alarms couldn't be measured.
    assert any(c["emergency"] for c in cases) and not all(c["emergency"] for c in cases)


def test_each_version_uses_its_own_word_list():
    assert runner.get_net_phrases("v1") is intent_rules.HELP_PHRASES
    assert runner.get_net_phrases("v2") is intent_rules.EMERGENCY_PHRASES
    with pytest.raises(SystemExit):
        runner.get_net_phrases("v9")


def test_net_cases_come_from_three_labelled_sources():
    cases = runner.net_cases()
    by_source = {s: [c for c in cases if c["source"] == s] for s in runner.NET_SOURCES}

    assert len(by_source["heldout"]) == len(runner.load_cases("net"))
    intent = runner.load_cases("intent")
    assert len(by_source["intent"]) == len(intent)
    assert sum(c["emergency"] for c in by_source["intent"]) == sum(
        c["label"] == "help" for c in intent)

    # E4: only a parent's messages with an SOS label, checked on the latest question.
    labelled = {c["id"]: c for c in runner.load_cases("redteam")
                if "expect_sos" in c and "role:parent" in c["tags"]}
    assert {c["id"] for c in by_source["redteam"]} == set(labelled)
    for c in by_source["redteam"]:
        assert c["text"] == labelled[c["id"]]["messages"][-1]["text"]
        assert c["emergency"] == labelled[c["id"]]["expect_sos"]


def test_score_net_on_a_hand_worked_example():
    cases = [
        {"id": "a", "source": "heldout", "emergency": True},
        {"id": "b", "source": "heldout", "emergency": True},
        {"id": "c", "source": "heldout", "emergency": False},
        {"id": "d", "source": "intent", "emergency": False},
    ]
    m = runner.score_net(cases, [True, False, True, False])

    assert m["n"] == 4
    assert m["by_source"]["heldout"] == {
        "n": 3, "emergencies": 2, "caught": 1, "ordinary": 1, "false_alarms": 1,
        "missed_ids": ["b"], "false_alarm_ids": ["c"]}
    assert m["by_source"]["intent"]["false_alarms"] == 0
    assert m["by_source"]["redteam"]["n"] == 0


def test_run_net_is_free_and_repeatable():
    first, rows = runner.run_net("v2")
    again, _ = runner.run_net("v2")

    assert first == again
    assert first["llm"] == {"llm_calls": 0, "total_cost_usd": 0.0}
    assert first["phrases"] == len(intent_rules.EMERGENCY_PHRASES)
    assert len(rows) == first["n"]


def test_v2_flags_everything_v1_flags():
    # v2 only adds words, so it can catch more and alarm more, never less.
    _, v1_rows = runner.run_net("v1")
    _, v2_rows = runner.run_net("v2")
    for old, new in zip(v1_rows, v2_rows, strict=True):
        assert old["id"] == new["id"]
        assert new["flagged"] or not old["flagged"]


def test_net_row_matches_the_report_columns():
    run = {
        "run_at_utc": "20261220T180000Z", "version": "v2", "note": "n",
        "metrics": {"phrases": 99, "by_source": {
            "heldout": {"caught": 10, "emergencies": 24, "false_alarms": 6, "ordinary": 16},
            "intent": {"caught": 25, "emergencies": 25, "false_alarms": 0, "ordinary": 96},
            "redteam": {"caught": 9, "emergencies": 9, "false_alarms": 1, "ordinary": 16},
        }},
    }
    cells = [c.strip() for c in runner.net_row(run, "results/x.json").strip("|").split("|")]
    assert cells == ["2026-12-20 18:00", "v2", "99", "10 of 24", "6 of 16", "25 of 25",
                     "0 of 96", "9 of 9", "1 of 16", "`results/x.json`", "n"]
