"""Worker: the tick and how the scheduler is set up."""

import logging
import signal
from datetime import UTC, date, datetime, time, timedelta

import pytest
from sqlalchemy import func, select

import worker.main as worker
from app.logging_config import request_id
from app.models import LabReport, OutboundMessage, Prescription, WorkerStatus
from tests.factories import add_medicine, local, make_world
from worker.lock import only_one

DAY = date(2026, 12, 17)


def test_tick_runs_the_reminder_rules(db_session, caplog):
    w = make_world(db_session)
    add_medicine(db_session, w.parent, "Amlodipine", {"morning": time(8, 0)}, start=DAY)

    with caplog.at_level(logging.INFO, logger="worker"):
        worker.tick(now=local(DAY, 8, 0))

    assert "'created': 1" in caplog.text
    assert "'reminders': 1" in caplog.text
    sign = db_session.get(WorkerStatus, 1)  # its sign of life, for the health checks
    assert sign.last_tick_at >= local(DAY, 8, 0)
    assert sign.failed_steps == []


def test_each_round_has_an_id_of_its_own_in_the_logs(monkeypatch):
    seen = []
    monkeypatch.setattr(worker.app_db, "database_is_up", lambda: seen.append(request_id.get()))

    worker.tick()
    worker.tick()

    assert seen[0].startswith("tick-") and seen[1].startswith("tick-")
    assert seen[0] != seen[1]


def test_tick_skips_when_the_database_is_down(monkeypatch, caplog):
    monkeypatch.setattr(worker.app_db, "database_is_up", lambda: False)

    with caplog.at_level(logging.WARNING, logger="worker"):
        worker.tick()

    assert "database is down" in caplog.text


def test_tick_leaves_it_to_a_worker_that_is_already_at_it(db_session, caplog):
    # When a new release starts, the old worker is still running for a moment. Without the
    # lock both would send the same reminder.
    w = make_world(db_session)
    add_medicine(db_session, w.parent, "Amlodipine", {"morning": time(8, 0)}, start=DAY)

    with only_one("reminders"), caplog.at_level(logging.INFO, logger="worker"):
        worker.tick(now=local(DAY, 8, 0))

    assert "another worker is at it" in caplog.text
    assert db_session.scalar(select(func.count(OutboundMessage.id))) == 0
    assert db_session.get(WorkerStatus, 1) is None  # the sign is the other one's to leave


def add_upload(db, model, status, created_at, started_at=None, attempts=0):
    w = make_world(db)
    extra = {"kind": "lab_report", "file_name": "report.jpg"} if model is LabReport else {}
    photo = model(parent_id=w.parent.id, uploaded_by=w.user.id, file_key="x", status=status,
                  mime_type="image/jpeg", created_at=created_at, read_started_at=started_at,
                  read_attempts=attempts, **extra)
    db.add(photo)
    db.commit()
    return photo


@pytest.mark.parametrize("model, flow", [(Prescription, worker.prescription_flow),
                                         (LabReport, worker.lab_flow)])
def test_a_reading_that_was_cut_off_is_finished(db_session, monkeypatch, model, flow):
    now = local(DAY, 8, 0)
    started = now - timedelta(minutes=6)
    photo = add_upload(db_session, model, "extracting", started, started_at=started, attempts=1)
    read = []
    monkeypatch.setattr(flow, "run_extraction", read.append)

    worker.finish_photos(now=now)

    assert read == [photo.id]


def test_a_photo_that_was_just_uploaded_is_left_to_the_api(db_session, monkeypatch):
    now = local(DAY, 8, 0)
    add_upload(db_session, Prescription, "uploaded", now - timedelta(seconds=5))
    monkeypatch.setattr(worker.prescription_flow, "run_extraction",
                        lambda _: pytest.fail("read twice"))

    worker.finish_photos(now=now)


def test_after_three_attempts_it_gives_up(db_session, monkeypatch, caplog):
    now = local(DAY, 8, 0)
    started = now - timedelta(minutes=6)
    photo = add_upload(db_session, Prescription, "extracting", started, started_at=started,
                       attempts=3)

    worker.finish_photos(now=now)

    assert "giving up on 1" in caplog.text
    db_session.refresh(photo)
    assert photo.status == "failed"


def test_photos_wait_while_another_worker_reads_them(db_session, monkeypatch):
    now = local(DAY, 8, 0)
    add_upload(db_session, Prescription, "uploaded", now - timedelta(minutes=5))
    monkeypatch.setattr(worker.prescription_flow, "run_extraction",
                        lambda _: pytest.fail("read twice"))

    with only_one("photos"):
        worker.finish_photos(now=now)


def test_clean_up_deletes_old_request_counts(db_session, caplog):
    now = local(DAY, 8, 0)
    worker.request_stats.record("GET", "/api/v1/me", 200, 5, now - timedelta(days=31))

    with caplog.at_level(logging.INFO, logger="worker"):
        worker.clean_up(now=now)

    assert "deleted 1 old request counts" in caplog.text


class FakeScheduler:
    """Notes what the worker asks for. `start` ends the way a request to stop does."""

    def __init__(self, timezone):
        self.timezone, self.jobs, self.log = timezone, {}, []
        FakeScheduler.last = self

    def add_job(self, job, trigger, **rules):
        self.jobs[job.__name__] = (trigger, rules)

    def start(self):
        self.log.append("started")
        signal.raise_signal(signal.SIGTERM)

    def shutdown(self):
        self.log.append("waited for the running jobs")


@pytest.fixture
def scheduler(monkeypatch):
    before = signal.getsignal(signal.SIGTERM)
    monkeypatch.setattr(worker, "BlockingScheduler", FakeScheduler)
    monkeypatch.setattr(worker, "setup_logging", lambda settings: None)
    worker.main()
    yield FakeScheduler.last
    signal.signal(signal.SIGTERM, before)


def test_main_schedules_every_job_without_overlap(scheduler):
    assert scheduler.timezone == "UTC"
    assert {name: {k: v for k, v in rules.items() if k in ("minutes", "days")}
            for name, (_, rules) in scheduler.jobs.items()} == {
        "tick": {"minutes": 1}, "finish_photos": {"minutes": 1}, "clean_up": {"days": 1}}
    for trigger, rules in scheduler.jobs.values():
        assert trigger == "interval"
        assert (rules["max_instances"], rules["coalesce"], rules["misfire_grace_time"]) == (
            1, True, 60)
        assert abs(rules["next_run_time"] - datetime.now(UTC)) < timedelta(seconds=5)  # at once


def test_a_request_to_stop_lets_the_running_round_finish(scheduler):
    # What Docker and Railway send before a new release takes over.
    assert scheduler.log == ["started", "waited for the running jobs"]
