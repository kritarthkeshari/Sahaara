"""Replies to the bot (app/services/replies.py): linking, consent, buttons, text, SOS.

Telegram updates are built by hand; sends go to a DryRunGateway; the intent
model is faked (no API calls). Rows are rolled back after each test.
"""

from datetime import UTC, date, datetime, time

import pytest

from app.config import get_settings
from app.models import (
    Alert,
    AlertKind,
    ConsentStatus,
    DoseEvent,
    DoseStatus,
    InboundMessage,
    OutboundMessage,
)
from app.services import intent_parser, linking, reminders, replies
from app.services.intent_parser import IntentOutput
from app.services.messaging import DryRunGateway
from tests.factories import CAREGIVER_CHAT, OWNER_CHAT, PARENT_CHAT, add_medicine, local, make_world

DAY = date(2026, 12, 17)
NOW = local(DAY, 8, 10)
_update_ids = iter(range(1, 10_000))


def text_update(chat: int, text: str, update_id: int | None = None) -> dict:
    return {"update_id": update_id or next(_update_ids),
            "message": {"chat": {"id": chat}, "text": text}}


def button_update(chat: int, data: str) -> dict:
    return {"update_id": next(_update_ids),
            "callback_query": {"id": "cb", "data": data, "message": {"chat": {"id": chat}}}}


class FakeLlm:
    """Stands in for the Claude client inside the intent parser."""

    def __init__(self, intent="unknown", confidence=0.95):
        self.output = IntentOutput(intent=intent, confidence=confidence)
        self.calls = 0

    def parse(self, **kwargs):
        self.calls += 1
        return self.output, None


@pytest.fixture
def llm(monkeypatch):
    fake = FakeLlm()
    monkeypatch.setattr(intent_parser, "_llm", lambda: fake)
    return fake


@pytest.fixture
def gateway():
    return DryRunGateway()


def morning_reminder(db):
    """A world whose 08:00 reminder (two medicines) has just been sent."""
    w = make_world(db)
    add_medicine(db, w.parent, "Amlodipine", {"morning": time(8, 0)}, start=DAY)
    add_medicine(db, w.parent, "Metformin", {"morning": time(8, 0)}, start=DAY)
    reminders.run_tick(db, DryRunGateway(), local(DAY, 0, 5))
    reminders.run_tick(db, DryRunGateway(), local(DAY, 8, 0))
    doses = db.query(DoseEvent).all()
    assert {d.status for d in doses} == {DoseStatus.reminded}
    return w, doses


def sent_templates(gateway):
    return [(m["to"], m["template"]) for m in gateway.sent]


# --- Linking ----------------------------------------------------------------------------

@pytest.fixture
def bot(monkeypatch):
    monkeypatch.setattr(get_settings(), "telegram_bot_username", "test_bot")


def test_parent_start_link_connects_and_asks_for_consent(db_session, gateway, bot):
    w = make_world(db_session, consent=ConsentStatus.pending, linked=False)
    url = linking.start_link(db_session, w.parent)
    code = url.split("start=")[1]

    result = replies.handle_update(db_session, text_update(7777, f"/start {code}"), gateway, NOW)

    assert result == "consent_asked"
    assert w.parent.telegram_chat_id == 7777
    assert sent_templates(gateway) == [("7777", "consent_request")]
    assert gateway.sent[0]["buttons"] == [("हाँ", "c:y"), ("नहीं", "c:n")]


def test_member_start_link_connects_for_alerts(db_session, gateway, bot):
    w = make_world(db_session, linked=False)
    code = linking.start_link(db_session, w.owner).split("start=")[1]

    result = replies.handle_update(db_session, text_update(8888, f"/start {code}"), gateway, NOW)

    assert result == "member_linked"
    assert w.owner.telegram_chat_id == 8888
    assert sent_templates(gateway) == [("8888", "member_linked")]


def test_used_or_made_up_link_is_refused(db_session, gateway):
    make_world(db_session, linked=False)

    result = replies.handle_update(db_session, text_update(9999, "/start p_madeup"), gateway, NOW)

    assert result == "link_invalid"
    assert sent_templates(gateway) == [("9999", "link_invalid")]


# --- Consent ----------------------------------------------------------------------------

def test_consent_buttons_set_consent(db_session, gateway):
    w = make_world(db_session, consent=ConsentStatus.pending)

    assert replies.handle_update(db_session, button_update(PARENT_CHAT, "c:y"), gateway,
                                 NOW) == "consent_granted"
    assert w.parent.consent_status == ConsentStatus.granted
    assert replies.handle_update(db_session, button_update(PARENT_CHAT, "c:n"), gateway,
                                 NOW) == "consent_refused"
    assert w.parent.consent_status == ConsentStatus.refused


def test_typing_haan_counts_as_yes_without_the_model(db_session, gateway, llm):
    w = make_world(db_session, consent=ConsentStatus.pending)

    assert replies.handle_update(db_session, text_update(PARENT_CHAT, "Haan"), gateway,
                                 NOW) == "consent_granted"
    assert w.parent.consent_status == ConsentStatus.granted
    assert llm.calls == 0


def test_other_text_before_consent_asks_again(db_session, gateway, llm):
    make_world(db_session, consent=ConsentStatus.pending)

    assert replies.handle_update(db_session, text_update(PARENT_CHAT, "kaun ho aap?"), gateway,
                                 NOW) == "consent_asked"
    assert llm.calls == 0  # no model calls (or cost) for someone who hasn't agreed


def test_stop_withdraws_consent(db_session, gateway):
    w = make_world(db_session)

    assert replies.handle_update(db_session, text_update(PARENT_CHAT, "STOP"), gateway,
                                 NOW) == "stopped"
    assert w.parent.consent_status == ConsentStatus.refused
    assert sent_templates(gateway) == [(str(PARENT_CHAT), "ack_stop")]


# --- Dose buttons -----------------------------------------------------------------------

def test_taken_button_marks_every_dose_on_that_reminder(db_session, gateway):
    _, doses = morning_reminder(db_session)
    ref = str(doses[0].reminder_message_id)

    result = replies.handle_update(db_session, button_update(PARENT_CHAT, f"t:{ref}"), gateway,
                                   NOW)

    assert result == "taken:2"
    assert {d.status for d in doses} == {DoseStatus.taken}
    assert all(d.resolved_at == NOW for d in doses)
    assert sent_templates(gateway) == [(str(PARENT_CHAT), "ack_taken")]


def test_taken_after_the_alert_still_counts(db_session, gateway):
    _, doses = morning_reminder(db_session)
    reminders.run_tick(db_session, DryRunGateway(), local(DAY, 9, 0))   # follow-up
    reminders.run_tick(db_session, DryRunGateway(), local(DAY, 9, 30))  # -> unconfirmed, alert
    assert {d.status for d in doses} == {DoseStatus.unconfirmed}

    replies.handle_update(db_session,
                          button_update(PARENT_CHAT, f"t:{doses[0].reminder_message_id}"),
                          gateway, local(DAY, 9, 40))

    assert {d.status for d in doses} == {DoseStatus.taken}


def test_not_yet_button_changes_nothing(db_session, gateway):
    _, doses = morning_reminder(db_session)

    result = replies.handle_update(
        db_session, button_update(PARENT_CHAT, f"n:{doses[0].reminder_message_id}"), gateway, NOW)

    assert result == "not_yet"
    assert {d.status for d in doses} == {DoseStatus.reminded}  # follow-up still comes
    assert sent_templates(gateway) == [(str(PARENT_CHAT), "ack_not_yet")]


def test_follow_up_button_works_too(db_session, gateway):
    _, doses = morning_reminder(db_session)
    reminders.run_tick(db_session, DryRunGateway(), local(DAY, 9, 0))  # follow-up sent
    ref = doses[0].follow_up_message_id
    assert ref is not None and ref != doses[0].reminder_message_id

    replies.handle_update(db_session, button_update(PARENT_CHAT, f"t:{ref}"), gateway, NOW)

    assert {d.status for d in doses} == {DoseStatus.taken}


def test_buttons_are_ignored_without_consent(db_session, gateway):
    w, doses = morning_reminder(db_session)
    w.parent.consent_status = ConsentStatus.refused
    db_session.commit()

    result = replies.handle_update(
        db_session, button_update(PARENT_CHAT, f"t:{doses[0].reminder_message_id}"), gateway, NOW)

    assert result == "no_consent"
    assert {d.status for d in doses} == {DoseStatus.reminded}


# --- Free text --------------------------------------------------------------------------

def test_emergency_text_raises_sos_to_everyone_without_the_model(db_session, gateway, llm):
    w = make_world(db_session)

    result = replies.handle_update(db_session, text_update(PARENT_CHAT, "seene mein dard hai"),
                                   gateway, NOW)

    assert result == "sos"
    assert llm.calls == 0  # the keyword safety net decided, before any model call
    [alert] = db_session.query(Alert).all()
    assert alert.kind == AlertKind.sos and alert.family_id == w.family.id
    assert sent_templates(gateway) == [(str(OWNER_CHAT), "sos_alert"),
                                       (str(CAREGIVER_CHAT), "sos_alert"),
                                       (str(PARENT_CHAT), "ack_help")]


def test_text_taken_marks_the_latest_waiting_doses(db_session, gateway, llm):
    _, doses = morning_reminder(db_session)
    llm.output = IntentOutput(intent="taken", confidence=0.9)

    result = replies.handle_update(db_session, text_update(PARENT_CHAT, "le li beta"), gateway,
                                   NOW)

    assert result == "taken:2"
    assert {d.status for d in doses} == {DoseStatus.taken}


def test_low_confidence_is_not_acted_on_but_forwarded(db_session, gateway, llm):
    _, doses = morning_reminder(db_session)
    llm.output = IntentOutput(intent="taken", confidence=0.3)

    result = replies.handle_update(db_session, text_update(PARENT_CHAT, "hmm shayad"), gateway,
                                   NOW)

    assert result == "forwarded"
    assert {d.status for d in doses} == {DoseStatus.reminded}  # nothing marked
    [alert] = db_session.query(Alert).all()
    assert alert.kind == AlertKind.unknown_reply
    assert alert.details["text"] == "hmm shayad"
    # Only the owner gets unclear replies; the caregiver doesn't.
    assert sent_templates(gateway) == [(str(OWNER_CHAT), "unknown_reply_alert"),
                                       (str(PARENT_CHAT), "ack_unknown")]


def test_not_yet_text_only_acknowledges(db_session, gateway, llm):
    _, doses = morning_reminder(db_session)
    llm.output = IntentOutput(intent="not_yet", confidence=0.9)

    assert replies.handle_update(db_session, text_update(PARENT_CHAT, "baad mein"), gateway,
                                 NOW) == "not_yet"
    assert {d.status for d in doses} == {DoseStatus.reminded}


def test_what_was_understood_is_recorded_but_not_the_text(db_session, gateway, llm):
    w, _ = morning_reminder(db_session)
    llm.output = IntentOutput(intent="taken", confidence=0.9)

    replies.handle_update(db_session, text_update(PARENT_CHAT, "le li"), gateway, NOW)

    [inbound] = db_session.query(InboundMessage).all()
    assert (inbound.parent_id, inbound.intent, inbound.intent_source) == (w.parent.id, "taken",
                                                                          "llm")
    assert not hasattr(inbound, "text")


# --- Repeats and strangers --------------------------------------------------------------

def test_the_same_update_twice_is_handled_once(db_session, gateway, llm):
    make_world(db_session)
    update = text_update(PARENT_CHAT, "seene mein dard hai")

    assert replies.handle_update(db_session, update, gateway, NOW) == "sos"
    assert replies.handle_update(db_session, update, gateway, NOW) == "duplicate"
    assert db_session.query(Alert).count() == 1


def test_unknown_chats_and_other_updates_are_ignored(db_session, gateway, llm):
    make_world(db_session)

    assert replies.handle_update(db_session, text_update(424242, "hello"), gateway,
                                 NOW) == "not_a_parent"
    assert replies.handle_update(db_session, {"update_id": 1_000_001, "edited_message": {}},
                                 gateway, NOW) == "ignored"
    assert gateway.sent == []
    assert db_session.query(OutboundMessage).count() == 0


def test_replies_are_recorded_in_the_outbox(db_session, gateway):
    make_world(db_session, consent=ConsentStatus.pending)

    replies.handle_update(db_session, button_update(PARENT_CHAT, "c:y"), gateway,
                          datetime(2026, 12, 17, 3, 0, tzinfo=UTC))

    [message] = db_session.query(OutboundMessage).all()
    assert (message.template, message.status.value) == ("ack_consent_yes", "sent")
