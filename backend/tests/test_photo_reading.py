"""One reader at a time, and no photo forgotten (app/services/photo_reading.py)."""

from datetime import UTC, datetime, timedelta

import pytest

from app.models import LabReport, LabReportKind, Prescription
from app.services import photo_reading
from app.services.photo_reading import MAX_ATTEMPTS
from tests.factories import make_world

NOW = datetime(2026, 12, 25, 10, 0, tzinfo=UTC)

both = pytest.mark.parametrize("model", [Prescription, LabReport])


def add_photo(db, model, status="uploaded", uploaded=timedelta(minutes=10), started=None,
              attempts=0, w=None):
    w = w or make_world(db)
    extra = ({"kind": LabReportKind.lab_report, "file_name": "report.jpg"}
             if model is LabReport else {})
    photo = model(parent_id=w.parent.id, uploaded_by=w.user.id, file_key="x", status=status,
                  mime_type="image/jpeg", created_at=NOW - uploaded, read_attempts=attempts,
                  read_started_at=NOW - started if started else None, **extra)
    db.add(photo)
    db.commit()
    return photo


@both
def test_only_one_reader_gets_a_photo(db_session, model):
    photo = add_photo(db_session, model)

    claimed = photo_reading.claim(db_session, model, photo.id, NOW)

    assert claimed.id == photo.id
    assert (claimed.status, claimed.read_started_at, claimed.read_attempts) == (
        "extracting", NOW, 1)
    assert photo_reading.claim(db_session, model, photo.id, NOW) is None


@both
@pytest.mark.parametrize("status", ["needs_review", "approved", "rejected", "failed"])
def test_a_photo_that_is_done_is_never_read_again(db_session, model, status):
    photo = add_photo(db_session, model, status=status, started=timedelta(days=1))

    assert photo_reading.claim(db_session, model, photo.id, NOW) is None
    assert photo_reading.left_behind(db_session, model, NOW) == []


@both
@pytest.mark.parametrize(
    "status, uploaded, started, left",
    [
        ("uploaded", timedelta(seconds=10), None, False),  # the API is about to start
        ("uploaded", timedelta(minutes=2), None, True),  # it never did
        ("extracting", timedelta(minutes=4), timedelta(minutes=4), False),  # still at it
        ("extracting", timedelta(minutes=6), timedelta(minutes=6), True),  # cut off
        ("extracting", timedelta(days=3), None, True),  # from before the time was kept
    ],
)
def test_which_photos_were_left_behind(db_session, model, status, uploaded, started, left):
    photo = add_photo(db_session, model, status=status, uploaded=uploaded, started=started)

    found = photo_reading.left_behind(db_session, model, NOW)

    assert found == ([photo.id] if left else [])
    if status == "extracting":  # and only then may someone else take it over
        assert (photo_reading.claim(db_session, model, photo.id, NOW) is not None) is left


@both
def test_the_connection_is_free_while_claude_reads(db_session, model):
    photo = add_photo(db_session, model)

    photo_reading.claim(db_session, model, photo.id, NOW)

    assert not db_session.in_transaction()


@both
def test_after_the_last_attempt_the_earner_types_it_in(db_session, model):
    photo = add_photo(db_session, model, status="extracting", started=timedelta(minutes=6),
                      attempts=MAX_ATTEMPTS)

    assert photo_reading.left_behind(db_session, model, NOW) == []
    assert photo_reading.give_up(db_session, model, NOW) == 1
    db_session.refresh(photo)
    assert photo.status == "failed"


@both
def test_giving_up_leaves_the_other_photos_alone(db_session, model):
    w = make_world(db_session)
    add_photo(db_session, model, status="extracting", started=timedelta(minutes=6), attempts=1,
              w=w)
    add_photo(db_session, model, status="needs_review", started=timedelta(days=1),
              attempts=MAX_ATTEMPTS, w=w)

    assert photo_reading.give_up(db_session, model, NOW) == 0


@both
def test_a_result_that_came_too_late_is_not_saved(db_session, model):
    photo = add_photo(db_session, model)
    photo_reading.claim(db_session, model, photo.id, NOW)
    assert photo_reading.still_mine(db_session, photo, NOW)

    # Six minutes later the worker took it over: the first reader has lost it.
    later = NOW + timedelta(minutes=6)
    photo_reading.claim(db_session, model, photo.id, later)
    assert not photo_reading.still_mine(db_session, photo, NOW)
    assert photo_reading.still_mine(db_session, photo, later)

    photo.status = "rejected"
    db_session.commit()
    assert not photo_reading.still_mine(db_session, photo, later)
