"""The daily limits (app/services/limits.py): when the day starts, and what is counted."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.config import get_settings
from app.models import (
    ChatTurn,
    LabReport,
    LabReportKind,
    LabReportStatus,
    LlmCall,
    LlmCallStatus,
    LlmPurpose,
    Prescription,
    PrescriptionStatus,
)
from app.services import limits
from app.services.storage import get_store
from tests.conftest import as_user
from tests.factories import CAREGIVER_PHONE, OWNER_PHONE, login, make_world

EARNER = as_user(OWNER_PHONE)
JPEG = b"\xff\xd8\xff\xe0fake-jpeg-bytes"

# 10:00 in India on 17 December. That day began at 18:30 UTC the evening before.
NOW = datetime(2026, 12, 17, 4, 30, tzinfo=UTC)
MIDNIGHT = datetime(2026, 12, 16, 18, 30, tzinfo=UTC)
YESTERDAY = MIDNIGHT - timedelta(seconds=1)


@pytest.fixture
def world(db_session):
    return make_world(db_session)


def prescription(world, user, at):
    return Prescription(parent_id=world.parent.id, uploaded_by=user.id, file_key="x",
                        mime_type="image/jpeg", status=PrescriptionStatus.approved, created_at=at)


def lab_report(world, user, at):
    return LabReport(parent_id=world.parent.id, uploaded_by=user.id, file_key="x", file_name="x",
                     mime_type="application/pdf", kind=LabReportKind.other,
                     status=LabReportStatus.stored, created_at=at)


def ai_call(cost, at, status=LlmCallStatus.ok):
    return LlmCall(purpose=LlmPurpose.rx_extract, model="m", prompt_version="v", status=status,
                   latency_ms=1, cost_usd=Decimal(cost), created_at=at)


def test_the_day_starts_at_midnight_in_india():
    assert limits.day_start(NOW) == MIDNIGHT
    assert limits.day_start(MIDNIGHT) == MIDNIGHT
    assert limits.day_start(YESTERDAY) == MIDNIGHT - timedelta(days=1)


def test_uploads_of_both_kinds_count_for_the_login_that_sent_them(db_session, world):
    caregiver = login(db_session, world.caregiver)
    db_session.add_all([prescription(world, world.user, MIDNIGHT),
                        lab_report(world, world.user, NOW),
                        prescription(world, world.user, YESTERDAY),  # another day
                        prescription(world, caregiver, NOW)])  # another login
    db_session.commit()

    assert limits.uploads_today(db_session, world.user, NOW) == 2


def test_typed_messages_count_for_the_login_that_sent_them(db_session, world):
    caregiver = login(db_session, world.caregiver)
    db_session.add_all([ChatTurn(user_id=user.id, family_id=world.family.id, role="earner",
                                 model_calls=1, kind="answer", created_at=at)
                        for user, at in [(world.user, MIDNIGHT), (world.user, YESTERDAY),
                                         (caregiver, NOW)]])
    db_session.commit()

    assert limits.messages_today(db_session, world.user, NOW) == 1


def test_the_cost_of_today_is_every_call_since_midnight(db_session):
    assert limits.ai_cost_today(db_session, NOW) == 0
    db_session.add_all([ai_call("0.02", MIDNIGHT), ai_call("0.03", NOW, LlmCallStatus.refusal),
                        ai_call("0.50", YESTERDAY)])
    db_session.commit()

    assert limits.ai_cost_today(db_session, NOW) == Decimal("0.05")


# --- Uploads through the API ------------------------------------------------------------------

@pytest.fixture
def two_a_day(monkeypatch):
    monkeypatch.setattr(get_settings(), "upload_daily_limit", 2)
    monkeypatch.setattr("app.services.prescription_flow.run_extraction", lambda photo_id: None)


def upload(client, world, headers=EARNER, path="prescriptions"):
    return client.post(f"/api/v1/parents/{world.parent.id}/{path}", headers=headers,
                       files={"file": ("photo.jpg", JPEG, "image/jpeg")})


def test_after_the_last_upload_of_the_day_the_next_is_refused(client, world, two_a_day,
                                                              monkeypatch):
    monkeypatch.setattr("app.services.lab_flow.run_extraction", lambda photo_id: None)
    assert upload(client, world).status_code == 202
    assert upload(client, world, path="lab-reports").status_code == 202

    saved = []
    monkeypatch.setattr(type(get_store()), "save", lambda *args: saved.append(args))
    for path in ("prescriptions", "lab-reports"):
        refusal = upload(client, world, path=path)
        assert refusal.status_code == 429
        assert refusal.json()["detail"].startswith("That's 2 uploads today")
    assert saved == []  # no file is left behind


def test_the_limit_is_per_login(client, db_session, world, two_a_day):
    login(db_session, world.caregiver)
    upload(client, world)
    upload(client, world)

    assert upload(client, world, as_user(CAREGIVER_PHONE)).status_code == 202


def test_the_last_upload_sent_twice_is_not_refused(client, world, two_a_day):
    with_key = {**EARNER, "Idempotency-Key": "a"}
    upload(client, world)
    first = upload(client, world, with_key)

    again = upload(client, world, with_key)  # the answer got lost on the way

    assert again.status_code == 202 and again.json()["id"] == first.json()["id"]
