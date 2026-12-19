"""The reminder rules (app/services/reminders.py), replayed with a fake clock.

Parent's day (Kolkata time): Amlodipine 08:00 + 21:00, Metformin 08:00.
08:00 reminder -> 09:00 follow-up -> 09:30 unconfirmed + alert to the owner.
"""

import logging
from datetime import date, time, timedelta

import pytest
from sqlalchemy import func, select

from app.models import (
    Alert,
    ConsentStatus,
    DoseEvent,
    DoseStatus,
    Frequency,
    MessageKind,
    MessageStatus,
    OutboundMessage,
)
from app.services import outbox, reminders
from app.services.messaging import DryRunGateway, GatewayError
from tests.factories import OWNER_CHAT, PARENT_CHAT, add_medicine, local, make_world

DAY = date(2026, 12, 17)  # a Thursday
MORNING, NIGHT = time(8, 0), time(21, 0)


@pytest.fixture
def world(db_session):
    w = make_world(db_session)
    add_medicine(db_session, w.parent, "Amlodipine", {"morning": MORNING, "night": NIGHT},
                 start=DAY)
    add_medicine(db_session, w.parent, "Metformin", {"morning": MORNING}, start=DAY,
                 strength="500 mg")
    return w


def events(db, status=None):
    query = select(DoseEvent).order_by(DoseEvent.scheduled_at)
    if status:
        query = query.where(DoseEvent.status == status)
    return db.scalars(query).all()


def messages(db, kind=None):
    query = select(OutboundMessage).order_by(OutboundMessage.created_at)
    if kind:
        query = query.where(OutboundMessage.kind == kind)
    return db.scalars(query).all()


# --- Creating dose events ------------------------------------------------------

def test_creates_todays_doses_at_the_parents_local_times(db_session, world):
    created = reminders.create_dose_events(db_session, local(DAY, 0, 5))

    assert created == 3
    times = sorted(e.scheduled_at for e in events(db_session))
    assert times == [local(DAY, 8), local(DAY, 8), local(DAY, 21)]
    assert local(DAY, 8).hour == 2 and local(DAY, 8).minute == 30  # 08:00 IST = 02:30 UTC


def test_creating_twice_makes_no_duplicates(db_session, world):
    reminders.create_dose_events(db_session, local(DAY, 0, 5))

    assert reminders.create_dose_events(db_session, local(DAY, 0, 6)) == 0
    assert len(events(db_session)) == 3


def test_no_consent_means_no_dose_events(db_session):
    w = make_world(db_session, consent=ConsentStatus.pending)
    add_medicine(db_session, w.parent, "Amlodipine", {"morning": MORNING}, start=DAY)

    assert reminders.create_dose_events(db_session, local(DAY, 0, 5)) == 0


def test_respects_start_end_and_weekdays(db_session):
    w = make_world(db_session)
    add_medicine(db_session, w.parent, "Starts tomorrow", {"morning": MORNING},
                 start=DAY + timedelta(days=1))
    add_medicine(db_session, w.parent, "Ended yesterday", {"morning": MORNING},
                 start=DAY - timedelta(days=10), end=DAY - timedelta(days=1))
    add_medicine(db_session, w.parent, "Sundays only", {"morning": MORNING}, start=DAY,
                 days=["sunday"], frequency=Frequency.weekly)
    add_medicine(db_session, w.parent, "Thursdays", {"morning": MORNING}, start=DAY,
                 days=["thursday"], frequency=Frequency.weekly)
    add_medicine(db_session, w.parent, "Last day today", {"morning": MORNING},
                 start=DAY - timedelta(days=29), end=DAY)

    reminders.create_dose_events(db_session, local(DAY, 0, 5))

    assert sorted(e.medicine.name for e in events(db_session)) == ["Last day today", "Thursdays"]


def test_doses_already_long_past_today_start_tomorrow(db_session, world):
    # Approved in the afternoon: no 08:00 dose today (it would be a false alarm).
    reminders.create_dose_events(db_session, local(DAY, 15, 0))

    assert [e.slot for e in events(db_session)] == ["night"]


# --- Reminders ------------------------------------------------------------------

def test_one_reminder_per_dose_time_covers_all_medicines(db_session, world):
    reminders.create_dose_events(db_session, local(DAY, 0, 5))

    assert reminders.queue_reminders(db_session, local(DAY, 7, 59)) == 0  # not yet
    assert reminders.queue_reminders(db_session, local(DAY, 8, 0)) == 1

    [reminder] = messages(db_session, MessageKind.reminder)
    assert reminder.parent_id == world.parent.id
    assert reminder.params == {"slot": "morning", "medicines": ["Amlodipine 5 mg",
                                                                "Metformin 500 mg"]}
    morning = events(db_session, DoseStatus.reminded)
    assert len(morning) == 2
    assert {e.reminder_message_id for e in morning} == {reminder.id}
    assert len(events(db_session, DoseStatus.scheduled)) == 1  # the night dose waits


def test_reminders_too_late_are_skipped_not_sent(db_session, world, caplog):
    reminders.create_dose_events(db_session, local(DAY, 0, 5))

    with caplog.at_level(logging.WARNING):
        reminders.queue_reminders(db_session, local(DAY, 9, 1))  # worker was down 08:00-09:01

    assert len(events(db_session, DoseStatus.skipped)) == 2
    assert messages(db_session) == []
    assert "skipped 2 dose reminders" in caplog.text


def test_withdrawn_consent_stops_reminders(db_session, world):
    reminders.create_dose_events(db_session, local(DAY, 0, 5))
    world.parent.consent_status = ConsentStatus.refused  # parent replied STOP
    db_session.commit()

    reminders.queue_reminders(db_session, local(DAY, 8, 0))

    assert messages(db_session) == []
    assert len(events(db_session, DoseStatus.skipped)) == 2


# --- A whole morning, through run_tick --------------------------------------------

def test_unanswered_dose_becomes_unconfirmed_and_alerts_the_owner(db_session, world):
    gateway = DryRunGateway()
    for hour, minute in [(0, 5), (8, 0), (8, 59), (9, 0), (9, 29), (9, 30)]:
        reminders.run_tick(db_session, gateway, local(DAY, hour, minute))

    assert [m["template"] for m in gateway.sent] == ["dose_reminder", "dose_follow_up",
                                                     "missed_dose_alert"]
    assert [m["to"] for m in gateway.sent] == [str(PARENT_CHAT), str(PARENT_CHAT),
                                               str(OWNER_CHAT)]
    morning = events(db_session, DoseStatus.unconfirmed)
    assert len(morning) == 2
    assert all(e.followed_up_at == local(DAY, 9, 0) for e in morning)

    [alert] = db_session.scalars(select(Alert)).all()
    assert alert.kind == "missed_dose"
    assert alert.details["medicines"] == ["Amlodipine 5 mg", "Metformin 500 mg"]
    assert alert.details["local_time"] == "08:00"
    # Missed-dose alerts go to the owner only (caregivers get SOS and low stock).
    assert str(world.caregiver.telegram_chat_id) not in [m["to"] for m in gateway.sent]


def test_answered_dose_gets_no_follow_up_or_alert(db_session, world):
    gateway = DryRunGateway()
    reminders.run_tick(db_session, gateway, local(DAY, 0, 5))
    reminders.run_tick(db_session, gateway, local(DAY, 8, 0))
    for event in events(db_session, DoseStatus.reminded):  # the parent tapped "Le li"
        event.status = DoseStatus.taken
    db_session.commit()

    for hour, minute in [(9, 0), (9, 30), (10, 0)]:
        reminders.run_tick(db_session, gateway, local(DAY, hour, minute))

    assert [m["template"] for m in gateway.sent] == ["dose_reminder"]
    assert db_session.scalar(select(func.count()).select_from(Alert)) == 0


# --- Sending (the outbox) -----------------------------------------------------------

def test_sent_messages_store_the_provider_id(db_session, world):
    gateway = DryRunGateway()
    reminders.create_dose_events(db_session, local(DAY, 0, 5))
    reminders.queue_reminders(db_session, local(DAY, 8, 0))

    counts = outbox.send_queued(db_session, gateway, local(DAY, 8, 0))

    assert counts == {"sent": 1, "retry": 0, "failed": 0}
    [message] = messages(db_session)
    assert message.status == MessageStatus.sent
    assert message.provider_message_id == gateway.sent[0]["id"]
    assert gateway.sent[0]["language"] == "hi"  # the parent's language


class BrokenGateway:
    def __init__(self):
        self.calls = 0

    def send_template(self, to, template, language, params, ref=None):
        self.calls += 1
        raise GatewayError(f"rate limited for chat {to}")


def test_failed_sends_are_retried_then_marked_failed(db_session, world, caplog):
    gateway = BrokenGateway()
    reminders.create_dose_events(db_session, local(DAY, 0, 5))
    reminders.queue_reminders(db_session, local(DAY, 8, 0))

    with caplog.at_level(logging.WARNING):
        results = [outbox.send_queued(db_session, gateway, local(DAY, 8, minute))
                   for minute in range(4)]

    assert [r["retry"] for r in results] == [1, 1, 0, 0]
    assert results[2]["failed"] == 1
    assert gateway.calls == 3  # a failed message isn't tried a fourth time
    [message] = messages(db_session)
    assert message.status == MessageStatus.failed
    assert message.attempts == 3
    assert message.last_error.startswith("GatewayError")
    assert f"chat {PARENT_CHAT}" not in caplog.text  # the error text isn't logged, only its type


def test_queued_message_is_not_sent_if_consent_is_withdrawn(db_session, world):
    reminders.create_dose_events(db_session, local(DAY, 0, 5))
    reminders.queue_reminders(db_session, local(DAY, 8, 0))
    world.parent.consent_status = ConsentStatus.refused
    db_session.commit()
    gateway = DryRunGateway()

    outbox.send_queued(db_session, gateway, local(DAY, 8, 1))

    assert gateway.sent == []
    assert messages(db_session)[0].last_error == "parent has not given consent"


def test_one_failing_step_does_not_stop_the_others(db_session, world, monkeypatch):
    def broken(db, now):
        raise RuntimeError("bug")

    monkeypatch.setattr(reminders, "queue_reminders", broken)

    results = reminders.run_tick(db_session, DryRunGateway(), local(DAY, 8, 0))

    assert results["reminders"] == "error"
    assert results["created"] == 3  # earlier step ran
    assert results["sends"] == {"sent": 0, "retry": 0, "failed": 0}  # later step ran too


def test_follow_up_delay_comes_from_settings(db_session, world, monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "follow_up_minutes", 5)
    reminders.create_dose_events(db_session, local(DAY, 0, 5))
    reminders.queue_reminders(db_session, local(DAY, 8, 0))

    assert reminders.queue_follow_ups(db_session, local(DAY, 8, 4)) == 0
    assert reminders.queue_follow_ups(db_session, local(DAY, 8, 5)) == 1
