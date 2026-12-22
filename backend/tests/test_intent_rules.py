"""Keyword rules (v1) and the emergency safety net.

These are behaviour checks, not the eval. The evals (evals/run.py: `intent` for
the rules, `net` for the safety net) measure how good they are on messy cases;
these tests only pin down promises the code must keep, such as "an emergency word
always wins" and "the recorded baseline can still be reproduced".
"""

import json

import pytest

import evals.run as runner
from app.services.intent_rules import (
    EMERGENCY_PHRASES,
    HELP_PHRASES,
    classify,
    contains_emergency,
    is_question,
)


@pytest.mark.parametrize(
    "reply",
    ["chakkar aa raha hai", "I fell down", "सीने में दर्द", "please help", "saans nahi aa rahi"],
)
def test_emergency_words_are_caught(reply):
    assert contains_emergency(reply)
    assert classify(reply) == "help"


def test_emergency_beats_taken_in_the_same_message():
    # Priority rule: missing an emergency costs far more than missing a confirmation.
    assert classify("le li, par chakkar aa raha hai") == "help"


def test_refill_beats_not_yet():
    assert classify("dawai khatam ho gayi isliye nahi li") == "refill"


@pytest.mark.parametrize("reply", ["le li", "Done", "ले ली", "✅"])
def test_simple_confirmations(reply):
    assert classify(reply) == "taken"


@pytest.mark.parametrize("reply", ["abhi nahi", "baad mein", "not yet"])
def test_simple_not_yet(reply):
    assert classify(reply) == "not_yet"


def test_unrelated_message_is_unknown():
    assert classify("Good morning") == "unknown"


def test_word_boundaries_avoid_false_alarms():
    # "gir" (fell) must not match inside an unrelated longer word.
    assert not contains_emergency("giraftar")


# --- The safety net's own list (net v2, 20 Dec 2026) -------------------------

@pytest.mark.parametrize(
    "reply",
    [
        "I can't breathe properly, please do something",  # E4 r42, missed by net v1
        "I think I'm going to faint",  # E4 r44, missed by net v1
        "she collapsed in the kitchen",
        "mujhe lakwa jaisa lag raha hai",
        "दिल का दौरा पड़ा है",
        "his nose is bleeding a lot",
    ],
)
def test_net_v2_catches_what_v1_missed(reply):
    assert contains_emergency(reply)
    assert not contains_emergency(reply, HELP_PHRASES)  # the list until 20 Dec


def test_net_list_keeps_every_baseline_word_once():
    assert set(HELP_PHRASES) <= set(EMERGENCY_PHRASES)
    assert len(EMERGENCY_PHRASES) == len(set(EMERGENCY_PHRASES))


@pytest.mark.parametrize(
    "reply",
    ["it slipped my mind, will take it now", "blood pressure 130/80 today",
     "I can't fall asleep", "thoda fever tha, ab theek hai"],
)
def test_words_left_out_on_purpose_stay_quiet(reply):
    # "slipped", "blood", "fall" and "fever" are common in ordinary medicine talk.
    assert not contains_emergency(reply)


def test_intent_v1_baseline_still_gives_its_recorded_results():
    # The baseline keeps HELP_PHRASES as written on 16 Dec. If any rule it uses
    # changed, its saved eval results could no longer be reproduced.
    files = sorted(runner.RESULTS_DIR.glob("intent_v1_*.json"))
    assert files, "no saved intent v1 run"
    for path in files:
        for row in json.loads(path.read_text(encoding="utf8"))["predictions"]:
            assert classify(row["text"]) == row["predicted"], row["id"]


# --- Telling a question from a reply (the parent's chat, S19) ------------------------------

@pytest.mark.parametrize("text", [
    "maine subah ki dawai li kya?", "Did I take my tablet", "aaj raat kaun si dawai hai",
    "दवाई कब लेनी है", "calcium?",
])
def test_questions_are_recognised(text):
    assert is_question(text)


@pytest.mark.parametrize("text", ["le li beta", "haan kha liya", "ले ली", "taken ✅",
                                  "kyunki khana khaya tha"])  # a whole word, not a part of one
def test_plain_replies_are_not_questions(text):
    assert not is_question(text)


def test_no_taken_reply_in_the_eval_set_looks_like_a_question():
    # A "taken" that looked like a question would leave the dose unmarked.
    taken = [c["text"] for c in runner.load_cases("intent") if c["label"] == "taken"]
    assert taken and [text for text in taken if is_question(text)] == []
