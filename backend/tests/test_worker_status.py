"""The worker's sign of life, and the places that look at it."""

from datetime import UTC, datetime, timedelta

import pytest

from app.services import worker_status
from worker import healthcheck

NOW = datetime(2026, 12, 25, 10, 40, tzinfo=UTC)
ALL_WELL = {"created": 0, "reminders": 2, "sends": {"sent": 2}}


def test_before_the_first_round_it_is_not_running(db_session):
    worker = worker_status.health(db_session, NOW)

    assert not worker.running
    assert worker.last_round_at is None


@pytest.mark.parametrize("age, running", [(60, True), (180, True), (181, False), (7200, False)])
def test_after_three_missed_rounds_it_counts_as_stopped(db_session, age, running):
    worker_status.leave_sign(db_session, NOW - timedelta(seconds=age), 35, ALL_WELL)

    assert worker_status.health(db_session, NOW).running is running


def test_there_is_one_row_with_the_last_round(db_session):
    worker_status.leave_sign(db_session, NOW - timedelta(minutes=1), 35, ALL_WELL)
    worker_status.leave_sign(db_session, NOW, 48, {**ALL_WELL, "reminders": "error"})

    worker = worker_status.health(db_session, NOW)
    assert (worker.last_round_at, worker.took_ms) == (NOW, 48)
    assert worker.failed_steps == ["reminders"]  # it runs, but not everything works


def test_the_address_that_is_called_from_outside(client, db_session):
    assert client.get("/api/v1/health/worker").status_code == 503

    worker_status.leave_sign(db_session, datetime.now(UTC), 35, ALL_WELL)

    answer = client.get("/api/v1/health/worker")  # no login needed
    assert answer.status_code == 200
    assert answer.json()["status"] == "ok"
    assert set(answer.json()) == {"status", "last_round_at"}  # nothing about anyone


def test_the_command_that_restarts_a_stuck_worker(db_session, capsys):
    assert healthcheck.main() == 1
    assert "never" in capsys.readouterr().out

    worker_status.leave_sign(db_session, datetime.now(UTC) - timedelta(minutes=10), 35, ALL_WELL)
    assert healthcheck.main() == 1

    worker_status.leave_sign(db_session, datetime.now(UTC), 35, ALL_WELL)
    assert healthcheck.main() == 0


def test_no_database_means_no_reminders(monkeypatch, capsys):
    def no_database():
        raise ConnectionError("password=secret")

    monkeypatch.setattr(healthcheck.app_db, "SessionLocal", no_database)

    assert healthcheck.main() == 1
    assert capsys.readouterr().out == "can't tell: ConnectionError\n"  # not the details
