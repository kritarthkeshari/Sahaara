"""What a log line looks like, and what never gets into one."""

import json
import logging
import sys

import pytest
from sqlalchemy.exc import IntegrityError

from app.config import Settings
from app.logging_config import error_places, error_type, request_id, setup_logging
from app.models import User

logger = logging.getLogger("some.module")


@pytest.fixture
def logs(capsys):
    """Switches the real logging on, as "development" or "production", and hands back what
    was written. Everything is put back afterwards."""
    names = ["", "uvicorn", "uvicorn.error", "uvicorn.access", "httpx", "httpx2", "httpcore",
             "httpcore2", "anthropic", "apscheduler", "python_multipart"]
    before = {n: (logging.getLogger(n).handlers, logging.getLogger(n).level,
                  logging.getLogger(n).propagate) for n in names}
    hook, current = sys.excepthook, request_id.set(None)

    def switch_on(app_env: str, level: str = "INFO"):
        setup_logging(Settings(_env_file=None, database_url="x", app_env=app_env,
                               log_level=level))
        return lambda: capsys.readouterr().out

    yield switch_on
    for name, (handlers, level, propagate) in before.items():
        logging.getLogger(name).handlers = handlers
        logging.getLogger(name).setLevel(level)
        logging.getLogger(name).propagate = propagate
    sys.excepthook = hook
    request_id.reset(current)


def fail_with(text: str):
    raise ValueError(text)


# --- Development ---


def test_development_lines_are_readable_and_masked(logs):
    written = logs("development")
    request_id.set("abc123")

    # The number arrives as a value, not in the text itself. It must still be masked.
    logger.info("sent reminder to %s", "+919876543210")

    line = written()
    assert "INFO some.module [abc123]: sent reminder to +91******3210" in line


def test_a_development_error_is_shown_whole_but_masked(logs):
    # This is where numbers used to get through: the details of an error are added after
    # the message, so masking the message alone wasn't enough.
    written = logs("development")

    try:
        fail_with("no user with phone 9876543210")
    except ValueError:
        logger.exception("step failed")

    text = written()
    assert "Traceback" in text
    assert "ValueError: no user with phone ******3210" in text
    assert "9876543210" not in text


# --- Production ---


def test_production_lines_are_json(logs):
    written = logs("production")
    request_id.set("abc123")

    logger.info("saved for %s", "+919876543210", extra={"fields": {"status": 201}})

    line = json.loads(written())
    assert line.pop("time").endswith("+00:00")
    assert line == {"level": "info", "logger": "some.module", "message": "saved for +91******3210",
                    "request_id": "abc123", "status": 201}


def test_one_event_is_one_line_even_with_a_line_break_in_it(logs):
    # Otherwise someone could write a fake log line by sending text with a line break.
    written = logs("production")

    logger.info("first\nERROR a line that isn't real")

    assert len(written().strip().splitlines()) == 1


def test_a_production_error_has_its_type_and_place_but_none_of_its_values(logs, db_session):
    # A real database error, which repeats the values it was given: here a name.
    written = logs("production")
    db_session.add(User(auth_uid="dev:Kamla Devi", phone="+919876543210"))
    db_session.flush()

    try:
        with db_session.begin_nested():
            db_session.add(User(auth_uid="dev:Kamla Devi", phone="+919876543211"))
    except IntegrityError as error:
        assert "Kamla Devi" in str(error)  # it's in there
        logger.exception("couldn't save")

    text = written()
    line = json.loads(text)
    assert "Kamla" not in text
    assert "987654" not in text
    assert line["level"] == "error"
    assert line["error"] == "IntegrityError from UniqueViolation"
    assert line["where"][0].startswith("tests/test_logging_config.py:")


def test_anything_but_development_counts_as_production(logs):
    # A word spelt wrong must not switch the readable errors on for the live app.
    written = logs("prod")

    logger.info("hello")

    assert json.loads(written())["message"] == "hello"


def test_an_error_outside_our_code_still_says_where():
    try:
        json.loads("{")
    except ValueError as error:
        steps = error.__traceback__.tb_next  # leave out this test's own line
        assert error_type(error) == "JSONDecodeError"
        assert len(error_places(steps)) == 1
        assert "json/decoder.py" in error_places(steps)[0]


# --- Everything goes through the same door ---


def test_lines_of_the_web_server_are_masked_too(logs):
    written = logs("development")
    server = logging.getLogger("uvicorn")
    server.handlers, server.propagate = [logging.StreamHandler()], False  # as uvicorn sets it
    written = logs("development")

    logging.getLogger("uvicorn.error").error("failed for +919876543210")
    logging.getLogger("uvicorn.access").info("GET /api/v1/me 200")

    text = written()
    assert "failed for +91******3210" in text
    assert "GET /api/v1/me" not in text  # app/request_log.py writes a line of its own


def test_logs_go_to_stdout(logs, capsys):
    logs("production")

    logger.info("hello")

    out, err = capsys.readouterr()
    assert "hello" in out
    assert err == ""


@pytest.mark.parametrize("library", ["anthropic._base_client", "httpx2", "httpcore2.http11"])
def test_even_at_debug_the_libraries_stay_quiet(logs, library):
    # At DEBUG the Anthropic library writes whole prompts, and the HTTP client the address
    # of each call, which holds the bot token.
    logs("production", level="DEBUG")

    assert logger.isEnabledFor(logging.DEBUG)
    assert not logging.getLogger(library).isEnabledFor(logging.INFO)


def test_an_error_that_stops_the_program_is_logged_like_any_other(logs):
    written = logs("production")

    try:
        fail_with("Kamla Devi, +919876543210")
    except ValueError:
        sys.excepthook(*sys.exc_info())  # what Python does when nothing catches it

    text = written()
    assert json.loads(text)["error"] == "ValueError"
    assert "Kamla" not in text


def test_a_wrong_setting_is_named_without_its_value():
    # The app stops at the start if a setting is wrong. The message must not print it,
    # because some settings are secrets.
    with pytest.raises(ValueError) as error:
        Settings(_env_file=None, database_url="x", follow_up_minutes="a-secret")

    assert "follow_up_minutes" in str(error.value)
    assert "a-secret" not in str(error.value)
