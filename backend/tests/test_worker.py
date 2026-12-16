"""Worker: the heartbeat tick and how the scheduler is set up."""

import logging

import worker.main as worker


def test_tick_logs_database_status(caplog):
    with caplog.at_level(logging.INFO, logger="worker"):
        worker.tick()

    assert "tick: database_up=True" in caplog.text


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
