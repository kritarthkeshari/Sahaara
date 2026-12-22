"""Telegram endpoints (app/api/telegram.py): the webhook and the Start links."""

import pytest

from app.config import get_settings
from app.models import Alert, InboundMessage, User
from tests.conftest import as_user
from tests.factories import CAREGIVER_PHONE, OWNER_PHONE, PARENT_CHAT, make_world

OWNER = as_user(OWNER_PHONE)
SECRET = "test-webhook-secret"


@pytest.fixture(autouse=True)
def telegram_settings(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "telegram_webhook_secret", SECRET)
    monkeypatch.setattr(settings, "telegram_bot_username", "test_bot")
    monkeypatch.setattr(settings, "messaging_backend", "dry_run")


SOS = {"update_id": 501, "message": {"chat": {"id": PARENT_CHAT}, "text": "help chahiye"}}


def test_webhook_handles_an_update(client, db_session):
    make_world(db_session)

    response = client.post("/api/v1/webhooks/telegram", json=SOS,
                           headers={"X-Telegram-Bot-Api-Secret-Token": SECRET})

    assert response.status_code == 200
    assert response.json() == {"ok": True, "result": "sos"}
    assert db_session.query(Alert).count() == 1


@pytest.mark.parametrize("headers", [{}, {"X-Telegram-Bot-Api-Secret-Token": "wrong"}])
def test_webhook_refuses_calls_without_the_secret(client, db_session, headers):
    make_world(db_session)

    response = client.post("/api/v1/webhooks/telegram", json=SOS, headers=headers)

    assert response.status_code == 401
    assert db_session.query(InboundMessage).count() == 0


def test_webhook_is_closed_when_no_secret_is_configured(client, db_session, monkeypatch):
    monkeypatch.setattr(get_settings(), "telegram_webhook_secret", "")

    response = client.post("/api/v1/webhooks/telegram", json=SOS,
                           headers={"X-Telegram-Bot-Api-Secret-Token": ""})

    assert response.status_code == 401


def test_owner_gets_the_parents_link(client, db_session):
    w = make_world(db_session, linked=False)

    response = client.get(f"/api/v1/parents/{w.parent.id}/telegram-link", headers=OWNER)

    assert response.status_code == 200
    body = response.json()
    assert body["url"].startswith("https://t.me/test_bot?start=p_")
    assert body["connected"] is False


def test_caregiver_cannot_get_the_parents_link(client, db_session):
    w = make_world(db_session, linked=False)
    caregiver_user = as_user(CAREGIVER_PHONE)
    # Give the caregiver a login so they are a real member of the family.
    user = User(auth_uid=f"dev:{CAREGIVER_PHONE}", phone=CAREGIVER_PHONE)
    db_session.add(user)
    db_session.flush()
    w.caregiver.user_id = user.id
    db_session.commit()

    response = client.get(f"/api/v1/parents/{w.parent.id}/telegram-link", headers=caregiver_user)

    assert response.status_code == 403


def test_member_gets_their_own_link_and_status(client, db_session):
    w = make_world(db_session)  # everyone already connected

    response = client.get(f"/api/v1/families/{w.family.id}/telegram-link", headers=OWNER)

    assert response.status_code == 200
    assert response.json()["connected"] is True
    assert "start=m_" in response.json()["url"]


def test_strangers_get_404(client, db_session):
    w = make_world(db_session)

    response = client.get(f"/api/v1/families/{w.family.id}/telegram-link",
                          headers=as_user("+919800000099"))

    assert response.status_code == 404


def test_every_telegram_endpoint_is_gone_while_its_switched_off(client, db_session, chat_mode):
    w = make_world(db_session)

    webhook = client.post("/api/v1/webhooks/telegram", json=SOS,
                          headers={"X-Telegram-Bot-Api-Secret-Token": SECRET})
    links = [client.get(path, headers=OWNER)
             for path in (f"/api/v1/parents/{w.parent.id}/telegram-link",
                          f"/api/v1/families/{w.family.id}/telegram-link")]

    assert [r.status_code for r in (webhook, *links)] == [404, 404, 404]
    assert db_session.query(InboundMessage).count() == 0


def test_missing_bot_username_is_503(client, db_session, monkeypatch):
    monkeypatch.setattr(get_settings(), "telegram_bot_username", "")
    w = make_world(db_session, linked=False)

    response = client.get(f"/api/v1/parents/{w.parent.id}/telegram-link", headers=OWNER)

    assert response.status_code == 503
