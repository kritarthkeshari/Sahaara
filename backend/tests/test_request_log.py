"""One ID, one log line and always an answer (app/request_log.py)."""

import logging

import pytest
from fastapi import BackgroundTasks, FastAPI
from fastapi.testclient import TestClient

from app.logging_config import request_id
from app.request_log import BROKEN, RequestLog, level_for
from app.services import request_stats
from tests.conftest import as_user
from tests.factories import OWNER_PHONE, make_world


@pytest.fixture
def small_app(db_session):
    """A tiny app of its own, with routes that misbehave on purpose. Its requests are
    counted too, so it needs the session that is rolled back."""
    app = FastAPI()
    log = logging.getLogger("inside")

    @app.get("/api/ok")
    def ok():
        log.info("in the route: %s", request_id.get())
        return {}

    @app.get("/api/broken")
    def broken():
        raise RuntimeError("Kamla Devi has no phone")

    @app.post("/api/slow")
    def slow(background: BackgroundTasks):
        background.add_task(lambda: log.info("background: %s", request_id.get()))
        return {}

    @app.post("/api/broken-later")
    def broken_later(background: BackgroundTasks):
        def fail():
            raise RuntimeError("the photo can't be read")

        background.add_task(fail)
        return {"saved": True}

    app.add_middleware(RequestLog)
    return TestClient(app)


def lines(caplog, logger="api"):
    return [(r.levelname, r.getMessage()) for r in caplog.records if r.name == logger]


def test_every_answer_has_its_own_id(client):
    ids = {client.get("/api/v1/me").headers["X-Request-ID"] for _ in range(3)}

    assert len(ids) == 3
    assert all(len(i) == 12 for i in ids)


def test_railways_id_is_used_when_it_looks_like_one(small_app):
    def id_for(sent: str) -> str:
        answer = small_app.get("/api/ok", headers={"X-Railway-Request-Id": sent})
        return answer.headers["X-Request-ID"]

    assert id_for("mG3kPq_7-xYz12345") == "mG3kPq_7-xYz12345"
    assert id_for("a b; <script>") != "a b; <script>"  # anyone can send a header
    assert id_for("x" * 500) != "x" * 500


def test_lines_from_the_route_carry_the_same_id(small_app, caplog):
    with caplog.at_level(logging.INFO):
        sent = small_app.get("/api/ok").headers["X-Request-ID"]

    assert lines(caplog, "inside") == [("INFO", f"in the route: {sent}")]


def test_the_line_names_the_route_not_the_record(client, db_session, caplog):
    w = make_world(db_session)

    with caplog.at_level(logging.DEBUG, logger="api"):
        client.get(f"/api/v1/parents/{w.parent.id}/stock", headers=as_user(OWNER_PHONE))
        client.get("/api/v1/nothing-here")
        client.get("/", follow_redirects=False)  # goes to the dashboard

    text = [message for _, message in lines(caplog)]
    assert text[0].startswith("GET /api/v1/parents/{parent_id}/stock 200 ")
    assert text[1].startswith("GET (no such address) 404 ")
    assert str(w.parent.id) not in caplog.text


@pytest.mark.parametrize(
    "method, status, ms, level",
    [
        ("GET", 200, 40, "DEBUG"),  # open pages ask every 5 seconds
        ("GET", 200, 1500, "INFO"),  # slow
        ("GET", 404, 40, "INFO"),
        ("POST", 201, 40, "INFO"),
        ("GET", 503, 40, "ERROR"),
        ("POST", 500, 40, "ERROR"),
    ],
)
def test_how_important_a_request_is(method, status, ms, level):
    assert logging.getLevelName(level_for(method, status, ms)) == level


def test_an_error_nobody_caught_is_answered_and_logged_once(small_app, caplog):
    answer = small_app.get("/api/broken")

    assert answer.status_code == 500
    assert answer.json() == {"detail": BROKEN}  # nothing about what went wrong inside
    assert len(answer.headers["X-Request-ID"]) == 12
    assert [m for _, m in lines(caplog)][0] == "unhandled error"
    assert lines(caplog)[1][0] == "ERROR"
    assert lines(caplog)[1][1].startswith("GET /api/broken 500 ")


def test_the_wait_ends_with_the_answer_not_with_the_work_after_it(small_app, caplog):
    # Reading a photo goes on for seconds after the upload was answered.
    with caplog.at_level(logging.INFO):
        sent = small_app.post("/api/slow").headers["X-Request-ID"]

    assert [r.name for r in caplog.records if r.name in ("api", "inside")] == ["api", "inside"]
    assert lines(caplog, "inside") == [("INFO", f"background: {sent}")]


def test_a_request_is_counted_after_its_database_connection_is_free(client, db_session,
                                                                    monkeypatch):
    # Otherwise every request would need two connections at once, and a busy moment could
    # take them all.
    steps = []
    real_close = db_session.__class__.close
    monkeypatch.setattr(db_session.__class__, "close",
                        lambda self: (steps.append("connection given back"), real_close(self)))
    monkeypatch.setattr(request_stats, "record", lambda *request: steps.append("counted"))
    make_world(db_session)

    client.get("/api/v1/me", headers=as_user(OWNER_PHONE))

    assert steps == ["connection given back", "counted"]


def test_an_error_after_the_answer_is_logged_and_changes_nothing(small_app, caplog):
    answer = small_app.post("/api/broken-later")

    assert answer.status_code == 200
    assert answer.json() == {"saved": True}
    assert ("ERROR", "unhandled error") in lines(caplog)


def test_a_refused_request_is_logged_without_the_number(client, caplog):
    with caplog.at_level(logging.INFO):
        answer = client.get("/api/v1/parents/not-a-real-id", headers=as_user("+919876543210"))

    assert answer.status_code == 422
    assert lines(caplog)[0][1].startswith("GET /api/v1/parents/{parent_id} 422 ")
    assert "9876543210" not in caplog.text
