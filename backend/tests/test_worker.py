"""Worker: the tick and how the scheduler is set up."""

import logging
from datetime import date, time

import worker.main as worker
from tests.factories import add_medicine, local, make_world

DAY = date(2026, 12, 17)


def test_tick_runs_the_reminder_rules(db_session, caplog):
    w = make_world(db_session)
    add_medicine(db_session, w.parent, "Amlodipine", {"morning": time(8, 0)}, start=DAY)

    with caplog.at_level(logging.INFO, logger="worker"):
        worker.tick(now=local(DAY, 8, 0))

    assert "'created': 1" in caplog.text
    assert "'reminders': 1" in caplog.text


def test_tick_skips_when_the_database_is_down(monkeypatch, caplog):
    monkeypatch.setattr(worker.app_db, "database_is_up", lambda: False)

    with caplog.at_level(logging.WARNING, logger="worker"):
        worker.tick()

    assert "database is down" in caplog.text


def test_main_schedules_tick_every_minute_without_overlap(monkeypatch):
    created = {}

    class FakeScheduler:
        def __init__(self, timezone):
            created["timezone"] = timezone
            created["jobs"] = []

        def add_job(self, func, trigger, **kwargs):
            created["jobs"].append((func, trigger, kwargs))

        def start(self):
            created["started"] = True

    ticks = []
    monkeypatch.setattr(worker, "BlockingScheduler", FakeScheduler)
    monkeypatch.setattr(worker, "setup_logging", lambda level: None)
    monkeypatch.setattr(worker, "tick", lambda: ticks.append(1))

    worker.main()

    assert created["timezone"] == "UTC"
    assert len(created["jobs"]) == 1
    func, trigger, kwargs = created["jobs"][0]
    assert trigger == "interval"
    assert kwargs == {"minutes": 1, "max_instances": 1, "coalesce": True}
    assert created["started"] is True
    assert ticks == [1]  # one tick straight away at start-up
