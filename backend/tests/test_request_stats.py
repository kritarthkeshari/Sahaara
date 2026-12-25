"""The tally of requests (app/services/request_stats.py)."""

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.models import RequestCount
from app.services import request_stats
from tests.conftest import as_user
from tests.factories import OWNER_PHONE, make_world

NOW = datetime(2026, 12, 25, 10, 40, tzinfo=UTC)
STOCK = "/api/v1/parents/{parent_id}/stock"


def counted(db):
    return db.scalars(select(RequestCount).execution_options(populate_existing=True)).all()


def test_requests_of_the_same_hour_add_up_in_one_row(db_session):
    request_stats.record("GET", STOCK, 200, 40, NOW)
    request_stats.record("GET", STOCK, 200, 1200, NOW + timedelta(minutes=15))
    request_stats.record("GET", STOCK, 200, 60, NOW)

    [row] = counted(db_session)
    assert row.hour == datetime(2026, 12, 25, 10, tzinfo=UTC)
    assert (row.requests, row.slow, row.total_ms, row.max_ms) == (3, 1, 1300, 1200)


def test_another_status_or_hour_is_another_row(db_session):
    request_stats.record("GET", STOCK, 200, 40, NOW)
    request_stats.record("GET", STOCK, 500, 40, NOW)
    request_stats.record("GET", STOCK, 200, 40, NOW + timedelta(hours=1))

    assert len(counted(db_session)) == 3


def test_the_last_24_hours_by_route_with_the_ones_to_look_at_first(db_session):
    for status, ms in [(200, 40), (200, 60), (500, 20), (503, 1100)]:
        request_stats.record("GET", STOCK, status, ms, NOW)
    request_stats.record("POST", "/api/v1/chat", 200, 3000, NOW - timedelta(hours=5))
    request_stats.record("GET", "/api/v1/me", 200, 9000, NOW - timedelta(hours=25))  # too old

    routes = request_stats.by_route(db_session, NOW)

    assert [r.route for r in routes] == ["GET /parents/{parent_id}/stock", "POST /chat"]
    stock = routes[0]
    assert (stock.requests, stock.errors, stock.slow, stock.avg_ms, stock.max_ms) == (
        4, 2, 1, 305, 1100)
    everything = request_stats.total(routes)
    assert (everything.requests, everything.errors, everything.slow, everything.avg_ms,
            everything.max_ms) == (5, 2, 2, 844, 3000)


def test_nothing_counted_yet(db_session):
    assert request_stats.by_route(db_session, NOW) == []
    assert request_stats.total([]).requests == 0


def test_what_is_worth_counting():
    assert request_stats.worth_counting(STOCK)
    # Not the health checks, the web app's files, or addresses a robot tries out.
    assert not request_stats.worth_counting("/api/v1/health")
    assert not request_stats.worth_counting("/api/v1/health/worker")
    assert not request_stats.worth_counting("(web app)")
    assert not request_stats.worth_counting("(no such address)")


def test_a_real_request_is_counted_once_under_its_pattern(client, db_session):
    w = make_world(db_session)

    client.get(f"/api/v1/parents/{w.parent.id}/stock", headers=as_user(OWNER_PHONE))
    client.get("/api/v1/no-such-address")
    client.get("/api/v1/health")

    [row] = counted(db_session)
    assert (row.method, row.route, row.status, row.requests) == ("GET", STOCK, 200, 1)


def test_if_counting_fails_the_request_does_not(client, db_session, monkeypatch, caplog):
    def no_database():
        raise ConnectionError("Kamla Devi's database is away")

    make_world(db_session)
    monkeypatch.setattr(request_stats.app_db, "SessionLocal", no_database)

    with caplog.at_level(logging.WARNING):
        request_stats.record("GET", STOCK, 200, 40, NOW)

    assert "could not count a request: ConnectionError" in caplog.text


def test_old_hours_are_deleted(db_session):
    request_stats.record("GET", STOCK, 200, 40, NOW - timedelta(days=31))
    request_stats.record("GET", STOCK, 200, 40, NOW - timedelta(days=29))

    assert request_stats.delete_old(db_session, NOW) == 1
    assert len(counted(db_session)) == 1
