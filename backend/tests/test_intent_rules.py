"""Keyword rules (v1) and the emergency safety net.

These are behaviour checks, not the eval. The eval (evals/run.py) measures how
good the rules are on 100+ messy cases; these tests only pin down promises the
code must keep, such as "an emergency word always wins".
"""

import pytest

from app.services.intent_rules import classify, contains_emergency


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
