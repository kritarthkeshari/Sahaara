"""Personal data must never reach the logs (guardrail, requirement 6)."""

import pytest

from app.logging_config import mask_pii


@pytest.mark.parametrize(
    "raw, masked",
    [
        ("+919876543210", "+91******3210"),
        ("919876543210", "91******3210"),
        ("+91 9876543210", "+91******3210"),
        ("9876543210", "******3210"),
        ("98765 43210", "******3210"),  # the way people write them
        ("+91 98765-43210", "+91******3210"),
        ("09876543210", "0******3210"),
        ("call 9876543210 now", "call ******3210 now"),
        ("+14155550100", "+******0100"),  # a family member abroad
        ("+447700900123 replied", "+******0123 replied"),
        ("mail me at a.b+x@gmail.com", "mail me at [email]"),
    ],
)
def test_mask_pii_hides_phones_and_emails(raw, masked):
    assert mask_pii(raw) == masked


@pytest.mark.parametrize(
    "safe",
    [
        "dose at 08:00",
        "order 12345",  # too short to be a phone number
        "id 1234567890123",  # too long to be a phone number
        "uuid 8f2c9a10-4b1e-4c7a",
        "2026-12-25T10:00:00.123+00:00",
    ],
)
def test_mask_pii_leaves_ordinary_text_alone(safe):
    assert mask_pii(safe) == safe


def test_telegram_bot_token_is_masked():
    token = "123456789:" + "AbC-dEf_" * 5  # made-up, token-shaped
    text = f"POST https://api.telegram.org/bot{token}/sendMessage failed"

    masked = mask_pii(text)

    assert token not in masked
    assert "bot[bot-token]/sendMessage" in masked
