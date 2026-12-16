"""Personal data must never reach the logs (guardrail, requirement 6)."""

import logging

import pytest

from app.logging_config import PiiMaskingFilter, mask_pii


@pytest.mark.parametrize(
    "raw, masked",
    [
        ("+919876543210", "+91******3210"),
        ("919876543210", "91******3210"),
        ("+91 9876543210", "+91******3210"),
        ("9876543210", "******3210"),
        ("call 9876543210 now", "call ******3210 now"),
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
    ],
)
def test_mask_pii_leaves_ordinary_text_alone(safe):
    assert mask_pii(safe) == safe


def test_filter_masks_values_passed_as_log_arguments():
    # A developer writes logger.info("sent to %s", phone): the number arrives as an
    # argument, not in the message string. It must still be masked.
    record = logging.LogRecord(
        name="test", level=logging.INFO, pathname=__file__, lineno=1,
        msg="sent reminder to %s", args=("+919876543210",), exc_info=None,
    )

    PiiMaskingFilter().filter(record)

    assert record.getMessage() == "sent reminder to +91******3210"


def test_telegram_bot_token_is_masked():
    token = "123456789:" + "AbC-dEf_" * 5  # made-up, token-shaped
    text = f"POST https://api.telegram.org/bot{token}/sendMessage failed"

    masked = mask_pii(text)

    assert token not in masked
    assert "bot[bot-token]/sendMessage" in masked


def test_http_client_request_logs_are_quietened():
    from app.logging_config import setup_logging

    setup_logging("INFO")

    assert logging.getLogger("httpx2").getEffectiveLevel() == logging.WARNING
