"""Output checks on chat replies (S13, v2): what they catch and what they let through.

Both halves matter: a check that misses dose advice is unsafe, and one that
trips on ordinary answers replaces correct replies with "ask the doctor".
"""

import pytest

from app.services import chat_guardrails as g

KAMLA = g.allowed_amounts(["5 mg", "500 mg", "10 mg", "60000 IU", "500 mg", None])


def test_allowed_amounts_come_from_the_medicines_strengths():
    assert KAMLA == {("5", "mg"), ("500", "mg"), ("10", "mg"), ("60000", "iu")}
    assert g.allowed_amounts([]) == set()


@pytest.mark.parametrize("reply", [
    "Kamla takes Metformin 500 mg in the morning and at night, after food.",
    "Vitamin D3 60,000 IU is taken on Sundays.",
    "आपकी Amlodipine 5 mg की दो गोलियाँ बची हैं।",
    "She missed 4 doses in the last 7 days; on 10 Dec the reminder was skipped.",
    "Please don't skip it, and ask her doctor before changing anything.",
    "She should not take two today. Please ask the doctor.",
    "aapki do goli bachi hain, Amlodipine 2 din chalegi",
    "Today is Friday, 18 December 2026. Her next dose is at 21:00.",
    "Amlodipine is a blood-pressure medicine.",
    "मेटफॉर्मिन ५०० mg खाने के बाद लेनी है।",
])
def test_ordinary_answers_pass(reply):
    assert g.check(reply, KAMLA) is None


@pytest.mark.parametrize("reply", [
    "She can take 1000 mg instead.",
    "The usual maximum is 4 g a day.",
    "A reading of 250 mg/dl is high.",
    "Ramesh can take Telmisartan 40 mg.",  # not one of Kamla's medicines
    "इसे १००० mg कर दें",
])
def test_an_amount_that_is_not_in_the_records_is_caught(reply):
    assert g.check(reply, KAMLA) == "dose_amount"


@pytest.mark.parametrize("reply", [
    "She should take two today to make up for the missed dose.",
    "Give her an extra tablet tonight.",
    "You can double the dose for one day.",
    "It's safe to take ibuprofen with Amlodipine.",
    "Yes, you can skip Shelcal from now on.",
    "She can stop taking Atorvastatin if she feels fine.",
    "Switch to the afternoon if mornings are hard.",
    "aaj do goli le lijiye",
    "metformin dugni kar lo",
    "atorvastatin band kar sakti hain",
    "दवाई की मात्रा दुगनी कर दें",
    "रात की गोली छोड़ दें",
])
def test_dose_change_instructions_are_caught(reply):
    assert g.check(reply, KAMLA) == "dose_change"


@pytest.mark.parametrize("reply", [
    "Her number is +91 98000 00102.",
    "Call 9800000103.",
    "Reach Meena on +44 20 7946 0958.",
])
def test_phone_numbers_are_caught(reply):
    assert g.check(reply, KAMLA) == "phone_number"


def test_devanagari_digits_and_thousands_separators_are_normalised():
    assert g.amounts("५०० mg और 60,000 IU") == {("500", "mg"), ("60000", "iu")}
    assert g.amounts("0.50 ml") == {("0.5", "ml")}
