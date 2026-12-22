"""The app's chatbox (app/services/chatbox.py, S19).

Telegram is switched off in every test here, and nobody in the test family has it:
reminders, answers and alerts all happen in the app. The intent model is faked (no API
calls). Rows are rolled back after each test.
"""

from datetime import UTC, date, datetime, time, timedelta

import pytest

from app.models import (
    Alert,
    AlertKind,
    ConsentStatus,
    DoseEvent,
    DoseStatus,
    InboundKind,
    InboundMessage,
    LlmCallStatus,
    LlmPurpose,
    MessageKind,
    MessageStatus,
    OutboundMessage,
    Parent,
)
from app.services import chatbox, doses, intent_parser, reminders, sos
from app.services.intent_parser import IntentOutput, IntentResult
from app.services.llm_client import MODEL, CallRecord
from app.services.messaging import ChatboxGateway
from tests.factories import add_medicine, local, make_world

pytestmark = pytest.mark.usefixtures("chat_mode")

DAY = date(2026, 12, 17)
NOW = local(DAY, 8, 10)
TURN = "00000000-0000-0000-0000-000000000001"


class FakeLlm:
    """Stands in for the Claude client inside the intent parser."""

    def __init__(self):
        self.output, self.related_ids = IntentOutput(intent="unknown", confidence=0.95), []

    def says(self, intent, confidence=0.95):
        self.output = IntentOutput(intent=intent, confidence=confidence)

    def parse(self, **kwargs):
        self.related_ids.append(kwargs["related_id"])
        return self.output, CallRecord(purpose=LlmPurpose.intent_classify, model=MODEL,
                                       prompt_version="t", status=LlmCallStatus.ok, latency_ms=5)


@pytest.fixture
def llm(monkeypatch):
    fake = FakeLlm()
    monkeypatch.setattr(intent_parser, "_llm", lambda: fake)
    return fake


@pytest.fixture
def gateway():
    return ChatboxGateway()


def morning_reminder(db, gateway):
    """A family without Telegram whose 08:00 reminder (two medicines) is in the chat."""
    w = make_world(db, linked=False)
    add_medicine(db, w.parent, "Amlodipine", {"morning": time(8, 0)}, start=DAY)
    add_medicine(db, w.parent, "Metformin", {"morning": time(8, 0)}, start=DAY)
    reminders.run_tick(db, gateway, local(DAY, 0, 5))
    reminders.run_tick(db, gateway, local(DAY, 8, 0))
    return w, db.query(DoseEvent).all()


def bot_lines(db, person, now=NOW):
    return [line for line in chatbox.lines_for(db, person, now) if line.sender == "bot"]


def read(db, gateway, parent, text, now=NOW):
    return chatbox.read_typed(db, gateway, now, parent, text, TURN)


# --- Reminders and their buttons ----------------------------------------------------------

def test_a_reminder_shows_in_the_chat_with_its_buttons(db_session, gateway):
    w, _ = morning_reminder(db_session, gateway)

    [line] = chatbox.lines_for(db_session, w.parent, NOW)

    assert (line.sender, line.kind, line.taken) == ("bot", "reminder", False)
    assert "Amlodipine" in line.text and "Metformin" in line.text
    assert line.buttons == [("ले ली ✅", f"t:{line.id}"), ("अभी नहीं", f"n:{line.id}")]


def test_tapping_taken_marks_the_doses_and_the_buttons_go_away(db_session, gateway):
    w, events = morning_reminder(db_session, gateway)
    [reminder] = bot_lines(db_session, w.parent)

    assert chatbox.tap(db_session, gateway, NOW, w.parent, f"t:{reminder.id}") == "taken:2"

    assert {(e.status, e.confirmed_via) for e in events} == {(DoseStatus.taken, "web_chat")}
    lines = chatbox.lines_for(db_session, w.parent, NOW)
    assert [(line.kind, line.intent) for line in lines if line.sender == "me"] == [
        ("button", "taken")]
    shown = {line.kind: line for line in bot_lines(db_session, w.parent)}
    assert (shown["reminder"].buttons, shown["reminder"].taken) == ([], True)
    assert shown["ack"].text == "धन्यवाद! दर्ज कर लिया ✅"


def test_not_yet_changes_nothing_so_the_follow_up_still_comes(db_session, gateway):
    w, events = morning_reminder(db_session, gateway)
    [reminder] = bot_lines(db_session, w.parent)

    assert chatbox.tap(db_session, gateway, NOW, w.parent, f"n:{reminder.id}") == "not_yet"
    reminders.run_tick(db_session, gateway, local(DAY, 9, 0))

    assert {e.status for e in events} == {DoseStatus.reminded}
    lines = {line.kind: line for line in bot_lines(db_session, w.parent)}
    # Only the newest question about these doses can be answered.
    assert lines["reminder"].buttons == []
    assert lines["follow_up"].buttons == [("ले ली ✅", f"t:{lines['follow_up'].id}"),
                                          ("अभी नहीं", f"n:{lines['follow_up'].id}")]


def test_a_late_answer_counts_for_12_hours(db_session, gateway, llm):
    w, events = morning_reminder(db_session, gateway)
    reminders.run_tick(db_session, gateway, local(DAY, 9, 0))   # follow-up
    reminders.run_tick(db_session, gateway, local(DAY, 9, 30))  # no reply: the earner is told
    assert {e.status for e in events} == {DoseStatus.unconfirmed}
    llm.says("taken")

    def buttons(now):
        return [b for line in bot_lines(db_session, w.parent, now) for b in line.buttons]

    assert len(buttons(local(DAY, 19, 59))) == 2
    assert buttons(local(DAY, 20, 0)) == []
    assert read(db_session, gateway, w.parent, "le li", local(DAY, 20, 0)) == (None, 1)
    inbound, _ = read(db_session, gateway, w.parent, "le li", local(DAY, 19, 59))
    assert inbound.intent == "taken"
    assert {e.status for e in events} == {DoseStatus.taken}


def test_a_dose_marked_on_another_screen_shows_as_taken_here(db_session, gateway):
    w, events = morning_reminder(db_session, gateway)

    doses.mark_taken(db_session, events, NOW, via="web_caregiver")

    [reminder] = bot_lines(db_session, w.parent)
    assert (reminder.buttons, reminder.taken) == ([], True)


def test_a_parent_cannot_answer_someone_elses_reminder(db_session, gateway):
    w, events = morning_reminder(db_session, gateway)
    other = Parent(family_id=w.family.id, name="Other parent", phone="+919800000006",
                   consent_status=ConsentStatus.granted)
    db_session.add(other)
    db_session.commit()

    for data in (f"t:{events[0].reminder_message_id}", "t:not-an-id", "x"):
        assert chatbox.tap(db_session, gateway, NOW, other, data) == "unknown_button"

    assert {e.status for e in events} == {DoseStatus.reminded}
    assert chatbox.lines_for(db_session, other, NOW) == []  # and no "Thank you! Noted"


# --- Alerts for the family ----------------------------------------------------------------

def test_a_missed_dose_shows_in_the_earners_chat_until_someone_has_seen_it(db_session, gateway):
    w, _ = morning_reminder(db_session, gateway)
    reminders.run_tick(db_session, gateway, local(DAY, 9, 0))
    reminders.run_tick(db_session, gateway, local(DAY, 9, 30))

    [line] = chatbox.lines_for(db_session, w.owner, NOW)
    assert "did not confirm the 08:00 dose" in line.text
    assert (line.kind, line.buttons) == ("alert", [])
    assert (line.alert.kind, line.alert.status, line.alert.seen_by) == ("missed_dose", "open",
                                                                       None)
    assert chatbox.lines_for(db_session, w.caregiver, NOW) == []  # missed doses: the earner

    alert = db_session.query(Alert).one()
    sos.acknowledge(db_session, gateway, NOW, alert, member=w.owner, user=None)
    [line] = chatbox.lines_for(db_session, w.owner, NOW)
    assert (line.alert.status, line.alert.seen_by, line.alert.seen_at) == (
        "acknowledged", "Earner", NOW)


def test_an_sos_reaches_everyones_chat_and_says_who_answered(db_session, gateway):
    w = make_world(db_session, linked=False)
    alert = sos.raise_sos(db_session, gateway, NOW, w.parent, "help", source="web_button")
    sos.acknowledge(db_session, gateway, NOW, alert, member=w.caregiver, user=None,
                    resolution="false_alarm")

    owner_lines = chatbox.lines_for(db_session, w.owner, NOW)

    [sos_line] = [line for line in owner_lines if line.alert]
    assert "SOS from Test parent" in sos_line.text
    assert (sos_line.alert.resolution, sos_line.alert.seen_by) == ("false_alarm", "Caregiver")
    [notice] = [line for line in owner_lines if not line.alert]
    assert "Caregiver has seen the SOS" in notice.text
    parent_text = [line.text for line in chatbox.lines_for(db_session, w.parent, NOW)]
    assert len(parent_text) == 2 and any("112" in text for text in parent_text)


# --- Reading the chat ---------------------------------------------------------------------

def test_opening_the_chat_marks_only_my_messages_as_opened(db_session, gateway):
    w = make_world(db_session, linked=False)
    sos.raise_sos(db_session, gateway, NOW, w.parent, "help", source="web_button")
    assert [chatbox.unopened(db_session, p) for p in (w.owner, w.caregiver, w.parent)] == [1, 1, 1]

    chatbox.mark_opened(db_session, chatbox.belongs_to(w.owner))

    assert [chatbox.unopened(db_session, p) for p in (w.owner, w.caregiver, w.parent)] == [0, 1, 1]
    statuses = {m.member_id: m.status for m in db_session.query(OutboundMessage)
                if m.member_id}
    assert statuses == {w.owner.id: MessageStatus.delivered, w.caregiver.id: MessageStatus.sent}


def test_the_lines_are_oldest_first_and_say_what_was_understood_not_typed(db_session):
    w = make_world(db_session, linked=False)
    t0 = datetime(2026, 12, 17, 2, 30, tzinfo=UTC)

    def out(minute, template, kind, status=MessageStatus.sent, **params):
        return OutboundMessage(parent_id=w.parent.id, kind=kind, template=template, params=params,
                               status=status, created_at=t0 + timedelta(minutes=minute))

    def back(minute, kind, intent):
        return InboundMessage(provider_update_id=f"chat:{minute}", parent_id=w.parent.id,
                              kind=kind, intent=intent, created_at=t0 + timedelta(minutes=minute))

    db_session.add_all([
        back(9, InboundKind.text, "taken"),
        out(10, "ack_taken", MessageKind.ack),
        out(0, "dose_reminder", MessageKind.reminder, slot="morning", medicines=["Amlodipine"]),
        back(1, InboundKind.command, None),  # an old Telegram /start says nothing here
        out(2, "retired_template", MessageKind.ack),
        # Not out yet, and a reminder that was dropped because consent was withdrawn.
        out(11, "ack_taken", MessageKind.ack, status=MessageStatus.queued),
        out(3, "dose_reminder", MessageKind.reminder, status=MessageStatus.failed,
            slot="night", medicines=["x"]),
        # An answer that never got out on Telegram can still be read here.
        out(4, "ack_help", MessageKind.ack, status=MessageStatus.failed),
    ])
    db_session.commit()

    lines = chatbox.lines_for(db_session, w.parent, NOW)

    assert [(line.sender, line.kind, line.intent) for line in lines] == [
        ("bot", "reminder", None), ("bot", "ack", None), ("bot", "ack", None),
        ("me", "text", "taken"), ("bot", "ack", None)]
    assert lines[1].text == "(retired_template)"
    assert "112" in lines[2].text
    assert lines[3].text is None  # what a person types is never stored


def test_only_the_last_lines_are_shown(db_session, monkeypatch):
    monkeypatch.setattr(chatbox, "MAX_LINES", 3)
    w = make_world(db_session, linked=False)
    t0 = datetime(2026, 12, 17, 2, 30, tzinfo=UTC)
    db_session.add_all([OutboundMessage(member_id=w.owner.id, kind=MessageKind.ack,
                                        template=f"line_{i}", status=MessageStatus.sent,
                                        created_at=t0 + timedelta(minutes=i)) for i in range(5)])
    db_session.commit()

    assert [line.text for line in chatbox.lines_for(db_session, w.owner, NOW)] == [
        "(line_2)", "(line_3)", "(line_4)"]


# --- Typing: a reply or a question? -------------------------------------------------------

def result(intent, source="llm", guess=None):
    return IntentResult(intent=intent, source=source, llm_intent=guess or intent)


@pytest.mark.parametrize("read_as, text, waiting, expected", [
    (result("taken"), "le li beta", True, True),
    (result("taken"), "le li beta", False, False),  # nothing to answer
    (result("not_yet"), "thodi der mein", True, True),
    (result("refill"), "goli khatam ho gayi", False, True),  # any time
    (result("help"), "bahut kamzori hai", False, True),  # any time
    (result("unknown"), "aaj raat kaun si dawai hai", True, False),
    # A question never marks a dose, whatever the model made of it.
    (result("taken"), "maine subah ki dawai li kya?", True, False),
    (result("taken"), "Did I take my tablet", True, False),
    # Unsure about a reply: it goes to the earner. Unsure, but clearly no reply: a question.
    (result("unknown", "llm_low_confidence", "taken"), "hmm shayad", True, True),
    (result("unknown", "llm_low_confidence", "help"), "theek nahi lag raha", False, True),
    (result("unknown", "llm_low_confidence", "unknown"), "achha", True, False),
    # The model is down: a person should see it, question or not.
    (IntentResult(intent="unknown", source="llm_failed"), "kya karun", False, True),
])
def test_what_counts_as_a_reply(read_as, text, waiting, expected):
    assert chatbox.is_reply(read_as, text, waiting) is expected


def test_typing_that_its_taken_marks_the_doses(db_session, gateway, llm):
    w, events = morning_reminder(db_session, gateway)
    llm.says("taken")

    inbound, calls = read(db_session, gateway, w.parent, "le li beta")

    assert (inbound.intent, inbound.intent_source, calls) == ("taken", "llm", 1)
    assert not hasattr(inbound, "text")
    assert {(e.status, e.confirmed_via) for e in events} == {(DoseStatus.taken, "web_chat")}
    assert llm.related_ids == [TURN]  # the model call is linked to its chat_turns row


def test_a_question_is_left_for_the_assistant_and_leaves_no_trace(db_session, gateway, llm):
    w, events = morning_reminder(db_session, gateway)
    llm.says("taken")

    assert read(db_session, gateway, w.parent, "maine subah ki dawai li kya?") == (None, 1)

    assert {e.status for e in events} == {DoseStatus.reminded}
    assert db_session.query(InboundMessage).count() == 0


@pytest.mark.parametrize("intent, confidence", [("taken", 0.3), ("refill", 0.95)])
def test_unsure_replies_and_refills_go_to_the_earner(db_session, gateway, llm, intent, confidence):
    w, events = morning_reminder(db_session, gateway)
    llm.says(intent, confidence)

    read(db_session, gateway, w.parent, "hmm, khatam")

    assert {e.status for e in events} == {DoseStatus.reminded}  # nothing marked
    [line] = chatbox.lines_for(db_session, w.owner, NOW)
    assert line.alert.kind == "unknown_reply" and "hmm, khatam" in line.text


def test_when_the_model_is_down_the_earner_reads_the_message(db_session, gateway, monkeypatch):
    w = make_world(db_session, linked=False)
    down = FakeLlm()
    down.output = None
    monkeypatch.setattr(intent_parser, "_llm", lambda: down)

    inbound, _ = read(db_session, gateway, w.parent, "kal se neend nahi aa rahi, kya karun?")

    assert (inbound.intent, inbound.intent_source) == ("unknown", "llm_failed")
    assert db_session.query(Alert).one().kind == AlertKind.unknown_reply


def test_emergency_words_raise_the_sos_without_the_model(db_session, gateway, llm):
    w = make_world(db_session, linked=False)

    inbound, calls = read(db_session, gateway, w.parent, "seene mein dard hai")

    assert (inbound.intent, inbound.intent_source, calls) == ("help", "safety_net", 0)
    alert = db_session.query(Alert).one()
    assert (alert.kind, alert.details["source"]) == (AlertKind.sos, "web_chat")
    assert llm.related_ids == []


def test_stop_turns_the_reminders_off_without_the_model(db_session, gateway, llm):
    w, _ = morning_reminder(db_session, gateway)
    assert not chatbox.needs_ai("Stop.")

    inbound, calls = read(db_session, gateway, w.parent, "Stop.")
    reminders.run_tick(db_session, gateway, local(DAY, 9, 0))

    assert (inbound.intent, calls) == ("stop", 0)
    assert w.parent.consent_status == ConsentStatus.refused
    assert {line.kind for line in bot_lines(db_session, w.parent)} == {"reminder", "ack"}
    assert llm.related_ids == []
