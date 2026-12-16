"""The messaging gateway (app/services/messaging.py)."""

import logging

import pytest

from app.config import get_settings
from app.services.messaging import DryRunGateway, get_gateway


def test_dry_run_records_sends_with_unique_ids():
    gateway = DryRunGateway()

    first = gateway.send_template("+919800000002", "dose_reminder", "hi", {"medicines": ["A"]})
    second = gateway.send_template("+919800000002", "dose_reminder", "hi", {"medicines": ["A"]})

    assert first != second
    assert first.startswith("dryrun-")
    assert [s["id"] for s in gateway.sent] == [first, second]


def test_dry_run_log_has_no_phone_or_medicines(caplog):
    with caplog.at_level(logging.INFO):
        DryRunGateway().send_template("+919800000002", "dose_reminder", "hi",
                                      {"medicines": ["Amlodipine 5 mg"]})

    assert "dose_reminder" in caplog.text
    assert "0000002" not in caplog.text
    assert "Amlodipine" not in caplog.text


def test_gateway_comes_from_settings(monkeypatch):
    assert isinstance(get_gateway(), DryRunGateway)

    monkeypatch.setattr(get_settings(), "messaging_backend", "carrier_pigeon")
    with pytest.raises(ValueError):
        get_gateway()
