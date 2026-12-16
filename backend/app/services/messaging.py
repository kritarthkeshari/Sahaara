"""How messages leave the system (SCOPE: `MessagingGateway`).

The reminder rules only call `send_template(...)`. Which gateway does the
sending is a setting (`MESSAGING_BACKEND`):

- "dry_run" (now): records the send and returns a fake message id. Nobody is
  contacted. Used until the WhatsApp Cloud API is connected, and in tests.
- "whatsapp" (next): the WhatsApp Cloud API client, with auth and retries.

A gateway raises `GatewayError` when a send fails; the outbox retries it later.
"""

import logging
import uuid
from dataclasses import dataclass, field
from typing import Protocol

from app.config import get_settings

logger = logging.getLogger(__name__)


class GatewayError(Exception):
    """The message couldn't be sent (network, rate limit, rejected template...)."""


class MessagingGateway(Protocol):
    def send_template(self, to_phone: str, template: str, language: str,
                      params: dict) -> str:
        """Send one template message. Returns the provider's message id."""
        ...


@dataclass
class DryRunGateway:
    """Pretends to send. Keeps what it 'sent' in memory, for tests and demos."""

    sent: list[dict] = field(default_factory=list)

    def send_template(self, to_phone: str, template: str, language: str,
                      params: dict) -> str:
        message_id = f"dryrun-{uuid.uuid4().hex}"
        self.sent.append({"to": to_phone, "template": template, "language": language,
                          "params": params, "id": message_id})
        # No phone number and no params in the log: they're personal and health data.
        logger.info("dry-run send: template=%s id=%s", template, message_id)
        return message_id


def get_gateway() -> MessagingGateway:
    backend = get_settings().messaging_backend
    if backend == "dry_run":
        return DryRunGateway()
    # "whatsapp" arrives with the integration. Failing loudly beats silently not sending.
    raise ValueError(f"unknown MESSAGING_BACKEND: {backend!r}")
