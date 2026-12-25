"""The limits at the door (app/request_limits.py): how many requests, and how big."""

import logging

import pytest
from fastapi import FastAPI, Request, UploadFile
from fastapi.testclient import TestClient

from app.main import app as real_app
from app.main import settings
from app.request_limits import TOO_BIG, TOO_MANY, RequestLimits
from app.request_log import RequestLog
from tests.conftest import as_user
from tests.factories import PARENT_PHONE, login, make_world


@pytest.fixture
def door(monkeypatch):
    """A small app that allows 3 requests a minute and 1,000 bytes; the clock is ours."""
    inner = FastAPI()

    @inner.get("/api/v1/hello")
    @inner.post("/api/v1/parents/{parent_id}/sos")
    @inner.get("/api/v1/me/alarms")
    def hello(parent_id: str = "") -> str:
        return "hello"

    @inner.post("/api/v1/text")
    async def text(request: Request) -> int:
        return len(await request.body())

    @inner.post("/api/v1/file")
    def upload(file: UploadFile) -> int:
        return len(file.file.read())

    clock = {"now": 1_000_000.0}
    monkeypatch.setattr("app.request_limits.time.time", lambda: clock["now"])
    client = TestClient(RequestLimits(inner, per_minute=3, max_bytes=1000))
    client.clock = clock
    return client


def ask(client, who="1.1.1.1", path="/api/v1/hello", method="GET"):
    return client.request(method, path, headers={"X-Real-IP": who})


def test_too_many_requests_wait_for_the_next_minute(door):
    assert [ask(door).status_code for _ in range(4)] == [200, 200, 200, 429]
    refusal = ask(door)
    assert refusal.json() == {"detail": TOO_MANY}
    wait = int(refusal.headers["Retry-After"])
    assert 1 <= wait <= 60

    door.clock["now"] += wait
    assert ask(door).status_code == 200


def test_one_visitor_does_not_use_up_another_ones(door):
    for _ in range(5):
        ask(door, "1.1.1.1")

    assert ask(door, "2.2.2.2").status_code == 200


def test_without_the_proxys_header_the_connection_counts(door):
    assert [door.get("/api/v1/hello").status_code for _ in range(4)] == [200, 200, 200, 429]


def test_help_always_gets_through(door):
    for _ in range(10):
        ask(door)

    assert ask(door, path="/api/v1/parents/p1/sos", method="POST").status_code == 200
    assert ask(door, path="/api/v1/me/alarms").status_code == 200
    # Only these exact addresses, not something that begins like one.
    assert ask(door, path="/api/v1/me/alarms/more").status_code == 429


def test_the_log_says_it_once_a_minute_and_not_who(door, caplog):
    with caplog.at_level(logging.WARNING, logger="api"):
        for _ in range(20):
            ask(door)

    assert caplog.messages == ["one visitor sent more than 3 requests in a minute"]


def test_a_request_that_is_too_big_is_stopped(door):
    assert door.post("/api/v1/text", content=b"x" * 1000).json() == 1000

    refusal = door.post("/api/v1/text", content=b"x" * 1001)
    assert (refusal.status_code, refusal.json()) == (413, {"detail": TOO_BIG})


def test_a_file_that_is_too_big_is_stopped_while_it_comes_in(door):
    assert door.post("/api/v1/file", files={"file": b"x" * 500}).json() == 500

    refusal = door.post("/api/v1/file", files={"file": b"x" * 5000})
    assert (refusal.status_code, refusal.json()) == (413, {"detail": TOO_BIG})


def test_a_request_that_hides_its_size_is_stopped_too(door):
    def pieces():  # sent piece by piece, without saying how much is to come
        for _ in range(20):
            yield b"x" * 100

    assert door.post("/api/v1/text", content=pieces()).status_code == 413


# --- The real app ---------------------------------------------------------------------------

def test_the_app_has_the_limits_outside_the_log():
    layers = [layer.cls for layer in real_app.user_middleware]  # outermost first
    limits = next(layer for layer in real_app.user_middleware if layer.cls is RequestLimits)

    assert layers.index(RequestLimits) < layers.index(RequestLog)
    assert limits.kwargs["max_bytes"] > settings.max_upload_bytes  # the largest photo fits


def test_every_address_that_is_never_refused_exists(client, db_session):
    # If one of these is renamed, the exception for it must be too.
    w = make_world(db_session)
    login(db_session, w.parent)
    me = as_user(PARENT_PHONE)

    assert client.post(f"/api/v1/parents/{w.parent.id}/sos", headers=me).status_code < 300
    assert client.get("/api/v1/me/alarms", headers=me).status_code == 200
