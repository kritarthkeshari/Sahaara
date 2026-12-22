"""Messaging gateways (app/services/messaging.py). Telegram is faked with a mock
HTTP transport: no network calls."""

import json
import logging

import httpx2
import pytest

from app.config import get_settings
from app.services.messaging import (
    ChatboxGateway,
    DryRunGateway,
    GatewayError,
    TelegramGateway,
    get_gateway,
)

TOKEN = "123456789:" + "A" * 35  # made-up, token-shaped


def fake_telegram(*responses):
    """A TelegramGateway whose HTTP calls get these responses in order."""
    calls = []
    queue = list(responses)

    def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append({"url": str(request.url), "json": json.loads(request.content)})
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        status, body = item
        return httpx2.Response(status, json=body)

    sleeps = []
    gateway = TelegramGateway(TOKEN, client=httpx2.Client(transport=httpx2.MockTransport(handler)),
                              sleep=sleeps.append)
    return gateway, calls, sleeps


OK_SENT = (200, {"ok": True, "result": {"message_id": 77, "chat": {"id": 1002}}})


# --- Dry run ------------------------------------------------------------------------

def test_dry_run_records_sends_with_unique_ids():
    gateway = DryRunGateway()

    first = gateway.send_template("1002", "ack_taken", "hi", {})
    second = gateway.send_template("1002", "ack_taken", "hi", {})

    assert first != second and first.startswith("dryrun-")
    assert gateway.sent[0]["text"] == "धन्यवाद! दर्ज कर लिया ✅"


def test_dry_run_log_has_no_chat_or_medicines(caplog):
    with caplog.at_level(logging.INFO):
        DryRunGateway().send_template("1002", "dose_reminder", "hi",
                                      {"medicines": ["Amlodipine 5 mg"]}, ref="r1")

    assert "dose_reminder" in caplog.text
    assert "1002" not in caplog.text
    assert "Amlodipine" not in caplog.text


# --- Telegram -------------------------------------------------------------------------

def test_telegram_sends_text_with_buttons():
    gateway, calls, _ = fake_telegram(OK_SENT)

    message_id = gateway.send_template("1002", "dose_reminder", "hi",
                                       {"medicines": ["Amlodipine 5 mg"]}, ref="abc")

    assert message_id == "1002:77"
    assert calls[0]["url"].endswith("/sendMessage")
    payload = calls[0]["json"]
    assert payload["chat_id"] == 1002
    assert "Amlodipine 5 mg" in payload["text"]
    buttons = payload["reply_markup"]["inline_keyboard"][0]
    assert [b["callback_data"] for b in buttons] == ["t:abc", "n:abc"]


def test_messages_without_buttons_send_no_keyboard():
    gateway, calls, _ = fake_telegram(OK_SENT)

    gateway.send_template("1002", "ack_taken", "hi", {})

    assert "reply_markup" not in calls[0]["json"]


def test_rate_limit_waits_as_told_then_retries():
    gateway, calls, sleeps = fake_telegram(
        (429, {"ok": False, "description": "Too Many Requests",
               "parameters": {"retry_after": 3}}),
        OK_SENT)

    assert gateway.send_template("1002", "ack_taken", "hi", {}) == "1002:77"
    assert sleeps == [3]
    assert len(calls) == 2


def test_server_and_network_errors_retry_with_backoff_then_give_up():
    gateway, calls, sleeps = fake_telegram(
        (502, {"ok": False, "description": "Bad Gateway"}),
        httpx2.ConnectError("connection refused"),
        (500, {"ok": False, "description": "Internal"}))

    with pytest.raises(GatewayError) as info:
        gateway.send_template("1002", "ack_taken", "hi", {})

    assert info.value.permanent is False  # the outbox may try again on a later tick
    assert sleeps == [1, 2]  # exponential backoff between the 3 tries
    assert len(calls) == 3


def test_blocked_bot_is_a_permanent_error_without_retries():
    gateway, calls, _ = fake_telegram(
        (403, {"ok": False, "description": "Forbidden: bot was blocked by the user"}))

    with pytest.raises(GatewayError) as info:
        gateway.send_template("1002", "ack_taken", "hi", {})

    assert info.value.permanent is True
    assert "blocked" in str(info.value)
    assert len(calls) == 1


def test_errors_never_contain_the_token():
    gateway, _, _ = fake_telegram(*[httpx2.ConnectError(f"failed for /bot{TOKEN}/x")] * 3)

    with pytest.raises(GatewayError) as info:
        gateway.send_template("1002", "ack_taken", "hi", {})

    assert TOKEN not in str(info.value)


def test_get_updates_uses_long_polling():
    gateway, calls, _ = fake_telegram((200, {"ok": True, "result": [{"update_id": 5}]}))

    assert gateway.get_updates(offset=5, timeout=25) == [{"update_id": 5}]
    assert calls[0]["json"] == {"timeout": 25, "offset": 5,
                                "allowed_updates": ["message", "callback_query"]}


def test_failed_callback_answer_is_only_logged(caplog):
    gateway, _, _ = fake_telegram((400, {"ok": False, "description": "query is too old"}))

    with caplog.at_level(logging.WARNING):
        gateway.answer_callback("cb1")  # doesn't raise

    assert "answerCallbackQuery failed" in caplog.text


# --- The app's own chatbox ------------------------------------------------------------

def test_the_chatbox_sends_nothing_but_refuses_a_broken_message():
    gateway = ChatboxGateway()

    ids = {gateway.send_template("chatbox", "ack_taken", "hi", {}) for _ in range(2)}

    assert len(ids) == 2 and all(i.startswith("chatbox-") for i in ids)
    with pytest.raises(KeyError):  # counted as a failed send, not a blank line in the chat
        gateway.send_template("chatbox", "dose_reminder", "hi", {})


# --- Choosing a gateway ---------------------------------------------------------------

def test_gateway_comes_from_settings(monkeypatch):
    settings = get_settings()
    assert isinstance(get_gateway(), DryRunGateway)

    monkeypatch.setattr(settings, "messaging_backend", "telegram")
    monkeypatch.setattr(settings, "telegram_bot_token", "")
    with pytest.raises(ValueError, match="TELEGRAM_BOT_TOKEN"):
        get_gateway()
    monkeypatch.setattr(settings, "telegram_bot_token", TOKEN)
    assert isinstance(get_gateway(), TelegramGateway)
    assert get_gateway() is get_gateway()  # reused, not rebuilt every tick

    monkeypatch.setattr(settings, "messaging_backend", "chat")
    assert isinstance(get_gateway(), ChatboxGateway)

    monkeypatch.setattr(settings, "messaging_backend", "carrier_pigeon")
    with pytest.raises(ValueError):
        get_gateway()
