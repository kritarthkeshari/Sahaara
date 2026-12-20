"""Message wording (app/services/message_texts.py)."""

import pytest

from app.services.message_texts import BUTTONS, TEXTS, render


def test_reminder_lists_medicines_one_per_line_with_buttons():
    text, buttons = render("dose_reminder", "hi", {"slot": "morning",
                                                   "medicines": ["A 5 mg", "B 500 mg"]}, ref="r1")

    assert "• A 5 mg\n• B 500 mg" in text
    assert buttons == [("ले ली ✅", "t:r1"), ("अभी नहीं", "n:r1")]


def test_alerts_put_medicines_on_one_line():
    text, buttons = render("missed_dose_alert", "en",
                           {"parent_name": "Ma", "time": "08:00", "medicines": ["A", "B"]})

    assert text == ("Missed dose: Ma did not confirm the 08:00 dose (A, B). "
                    "Please check on them.")
    assert buttons == []


def test_english_parent_gets_english():
    text, buttons = render("consent_request", "en", {})

    assert text.startswith("Hello!")
    assert buttons == [("Yes", "c:y"), ("No", "c:n")]


def test_consent_request_says_where_the_data_is_kept_before_asking():
    # DPDP: the parent should know their data is stored outside India before saying yes.
    hindi, _ = render("consent_request", "hi", {})
    english, _ = render("consent_request", "en", {})

    assert "सिंगापुर" in hindi
    assert "Singapore" in english
    assert english.index("Singapore") < english.index("Would you like")
    assert "STOP" in hindi and "STOP" in english


def test_english_only_messages_fall_back_to_english():
    text, _ = render("member_linked", "hi", {})

    assert text.startswith("Connected.")


# Enough values for any template to render.
ALL_PARAMS = {"medicines": ["x"], "slot": "morning", "parent_name": "Ma", "text": "help",
              "phone": "+919800000002", "time": "08:00", "who": "Earner",
              "resolution": "they're on it", "medicine": "A 5 mg", "days_left": 2,
              "units_left": "4"}


@pytest.mark.parametrize("template", sorted(BUTTONS))
def test_button_data_fits_telegrams_64_byte_limit(template):
    ref = "12345678-1234-1234-1234-123456789012"  # a UUID, the longest ref we use
    for language in TEXTS[template]:
        _, buttons = render(template, language, ALL_PARAMS, ref)
        assert all(len(data.encode()) <= 64 for _, data in buttons)


@pytest.mark.parametrize("template", sorted(TEXTS))
def test_every_message_renders_in_each_of_its_languages(template):
    for language in TEXTS[template]:
        text, _ = render(template, language, ALL_PARAMS, ref="r1")
        assert text and "{" not in text


def test_sos_alert_has_the_phone_and_both_acknowledge_buttons():
    text, buttons = render("sos_alert", "en", ALL_PARAMS, ref="m1")

    assert "+919800000002" in text
    assert buttons == [("I've seen it ✅", "a:m1"), ("False alarm", "f:m1")]


def test_the_parents_help_reply_is_fixed_text_that_says_to_call_112():
    hindi, _ = render("ack_help", "hi", {})
    english, _ = render("ack_help", "en", {})

    assert "112" in hindi and "112" in english
