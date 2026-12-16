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


def test_english_only_messages_fall_back_to_english():
    text, _ = render("member_linked", "hi", {})

    assert text.startswith("Connected.")


@pytest.mark.parametrize("template", sorted(BUTTONS))
def test_button_data_fits_telegrams_64_byte_limit(template):
    ref = "12345678-1234-1234-1234-123456789012"  # a UUID, the longest ref we use
    for language in TEXTS[template]:
        _, buttons = render(template, language, {"medicines": ["x"], "slot": "morning"}, ref)
        assert all(len(data.encode()) <= 64 for _, data in buttons)
