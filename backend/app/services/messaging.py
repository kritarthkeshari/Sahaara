"""How messages leave the system (SCOPE: `MessagingGateway`).

The reminder rules only call `send_template(...)`. Which gateway does the
sending is a setting (`MESSAGING_BACKEND`):

- "chat": the app's own chatbox. Nothing is sent anywhere: the message is a row
  in the outbox and the chat page shows it from there (services/chatbox.py).
- "telegram": the Telegram Bot API. Auth is the bot token (from .env / the
  host's secret variables). Rate limits (429) and server errors are retried
  with backoff; other errors (e.g. the user blocked the bot) are permanent.
- "dry_run": the Telegram path with a fake send. Nobody is contacted. Used in tests.

A gateway raises `GatewayError` when a send fails; `permanent=True` tells the
outbox not to try again.
"""

import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Protocol

import httpx2

from app.config import get_settings
from app.services.message_texts import render

logger = logging.getLogger(__name__)

TELEGRAM_API = "https://api.telegram.org"


class GatewayError(Exception):
    """The message couldn't be sent."""

    def __init__(self, message: str, permanent: bool = False):
        super().__init__(message)
        self.permanent = permanent


class MessagingGateway(Protocol):
    def send_template(self, to: str, template: str, language: str, params: dict,
                      ref: str | None = None) -> str:
        """Send one message to a chat. Returns the provider's message id."""
        ...

    def answer_callback(self, callback_id: str) -> None:
        """Tell Telegram a button tap was received (stops the loading spinner)."""
        ...


@dataclass
class DryRunGateway:
    """Pretends to send. Keeps what it 'sent' in memory, for tests and demos."""

    sent: list[dict] = field(default_factory=list)

    def send_template(self, to: str, template: str, language: str, params: dict,
                      ref: str | None = None) -> str:
        message_id = f"dryrun-{uuid.uuid4().hex}"
        text, buttons = render(template, language, params, ref)
        self.sent.append({"to": to, "template": template, "language": language,
                          "params": params, "ref": ref, "text": text, "buttons": buttons,
                          "id": message_id})
        # No chat id, text or params in the log: they're personal and health data.
        logger.info("dry-run send: template=%s id=%s", template, message_id)
        return message_id

    def answer_callback(self, callback_id: str) -> None:
        return None


class ChatboxGateway:
    """The app's own chatbox: the page reads the message from the outbox, so there's nothing
    to send. Rendering it once here makes a broken message fail now, where it's counted,
    instead of on someone's screen."""

    def send_template(self, to: str, template: str, language: str, params: dict,
                      ref: str | None = None) -> str:
        render(template, language, params, ref)
        return f"chatbox-{uuid.uuid4().hex}"

    def answer_callback(self, callback_id: str) -> None:
        return None


class TelegramGateway:
    """The Telegram Bot API client, with retries for temporary failures."""

    def __init__(self, token: str, client: httpx2.Client | None = None,
                 sleep=time.sleep, max_tries: int = 3):
        self.token = token
        self.client = client or httpx2.Client(timeout=10.0)
        self.sleep = sleep
        self.max_tries = max_tries

    def call(self, method: str, payload: dict, timeout: float = 10.0) -> dict | list:
        """One Bot API call. Retries 429 / 5xx / network errors, up to `max_tries`."""
        last_error = "no attempt made"
        for attempt in range(1, self.max_tries + 1):
            wait = 2 ** (attempt - 1)  # 1s, 2s, 4s
            try:
                response = self.client.post(f"{TELEGRAM_API}/bot{self.token}/{method}",
                                            json=payload, timeout=timeout)
            except httpx2.TransportError as exc:
                # Never use str(exc): it can contain the URL, and the URL contains the token.
                last_error = f"network error ({type(exc).__name__})"
            else:
                try:
                    body = response.json()
                except ValueError:
                    body = {}
                if response.status_code == 200 and body.get("ok"):
                    return body["result"]
                description = str(body.get("description", "no description"))[:200]
                last_error = f"telegram {response.status_code}: {description}"
                if response.status_code == 429:
                    wait = int(body.get("parameters", {}).get("retry_after", wait))
                elif response.status_code < 500:
                    # 400 bad request, 403 bot blocked by the user...: retrying won't help.
                    raise GatewayError(last_error, permanent=True)
            if attempt < self.max_tries:
                self.sleep(min(wait, 10))
        raise GatewayError(last_error)

    def send_template(self, to: str, template: str, language: str, params: dict,
                      ref: str | None = None) -> str:
        text, buttons = render(template, language, params, ref)
        payload: dict = {"chat_id": int(to), "text": text}
        if buttons:
            payload["reply_markup"] = {"inline_keyboard": [[
                {"text": label, "callback_data": data} for label, data in buttons
            ]]}
        result = self.call("sendMessage", payload)
        return f"{result['chat']['id']}:{result['message_id']}"

    def answer_callback(self, callback_id: str) -> None:
        try:
            self.call("answerCallbackQuery", {"callback_query_id": callback_id})
        except GatewayError as exc:
            # Only the spinner on the button is affected; the tap is still handled.
            logger.warning("answerCallbackQuery failed: %s", exc)

    def get_updates(self, offset: int | None, timeout: int = 25) -> list[dict]:
        """Long polling, for local development (no public URL needed)."""
        payload = {"timeout": timeout, "allowed_updates": ["message", "callback_query"]}
        if offset is not None:
            payload["offset"] = offset
        return self.call("getUpdates", payload, timeout=timeout + 10)


_telegram_gateways: dict[str, TelegramGateway] = {}


def get_gateway() -> MessagingGateway:
    settings = get_settings()
    if settings.messaging_backend == "chat":
        return ChatboxGateway()
    if settings.messaging_backend == "dry_run":
        return DryRunGateway()
    if settings.messaging_backend == "telegram":
        token = settings.telegram_bot_token
        if not token:
            raise ValueError("MESSAGING_BACKEND=telegram needs TELEGRAM_BOT_TOKEN")
        # One client per token, reused, so the worker (every minute) and the
        # webhook (every reply) don't open a new HTTP connection pool each time.
        if token not in _telegram_gateways:
            _telegram_gateways[token] = TelegramGateway(token)
        return _telegram_gateways[token]
    # Failing loudly beats silently not sending.
    raise ValueError(f"unknown MESSAGING_BACKEND: {settings.messaging_backend!r}")
