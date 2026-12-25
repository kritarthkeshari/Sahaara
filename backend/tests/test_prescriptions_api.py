"""Prescription upload -> extraction -> review -> approve/reject, end to end.

Claude is replaced by a fake reader, so no API calls and no cost. The key
promise tested here is the guardrail: no medicine or reminder exists until the
family owner approves.
"""

import uuid
from datetime import date

import pytest

from app.models import FamilyMember, MemberRole
from app.services import prescription_flow as flow
from app.services.llm_client import CallRecord
from app.services.rx_extraction import ExtractedMedicine, RxExtraction
from tests.conftest import as_user
from tests.test_families_api import EARNER, STRANGER, add_parent, create_family

JPEG = b"\xff\xd8\xff\xe0fake-jpeg-bytes"


def ai_medicine(**overrides):
    values = {"name": "Amlodipine", "strength": "5 mg", "form": "tablet", "units_per_dose": 1,
              "frequency": "daily", "timings": ["morning"], "days_of_week": [],
              "duration_days": 30, "instructions": None, "confidence": 0.9}
    return ExtractedMedicine(**{**values, **overrides})


@pytest.fixture
def fake_reader(monkeypatch):
    """Replace Claude: returns two medicines, one of them low-confidence."""
    calls = []

    def reader(image, media_type, related_id=None):
        calls.append((image, media_type, related_id))
        result = RxExtraction(medicines=[ai_medicine(),
                                         ai_medicine(name="Paracetamol", strength="650 mg",
                                                     frequency=None, timings=[],
                                                     confidence=0.4)],
                              multiple_patients=False, unreadable_parts=[])
        return result, CallRecord(purpose="rx_extract", model="fake", prompt_version="rx_v1",
                                  status="ok", latency_ms=1)

    monkeypatch.setattr(flow, "extract_prescription", reader)
    return calls


@pytest.fixture
def parent(client):
    family = create_family(client)
    return add_parent(client, family["id"], morning_time="07:30:00").json()


def upload(client, parent_id, data=JPEG, content_type="image/jpeg", headers=EARNER):
    return client.post(f"/api/v1/parents/{parent_id}/prescriptions", headers=headers,
                       files={"file": ("rx.jpg", data, content_type)})


def approve(client, prescription_id, medicines, headers=EARNER):
    return client.post(f"/api/v1/prescriptions/{prescription_id}/approve",
                       json={"medicines": medicines}, headers=headers)


DAILY = {"name": "Amlodipine", "strength": "5 mg", "form": "tablet", "units_per_dose": 1,
         "frequency": "daily", "timings": ["morning", "night"], "duration_days": 30}
SOS = {"name": "Paracetamol", "strength": "650 mg", "form": "tablet", "units_per_dose": 1,
       "frequency": "as_needed", "instructions": "if fever"}
WEEKLY = {"name": "Cholecalciferol", "strength": "60000 IU", "form": "capsule",
          "units_per_dose": 1, "frequency": "weekly", "timings": ["morning"],
          "days_of_week": ["sunday"]}


# --- Upload and extraction ----------------------------------------------------

def test_upload_then_extraction_waits_for_review(client, parent, fake_reader):
    response = upload(client, parent["id"])

    assert response.status_code == 202
    prescription_id = response.json()["id"]
    assert fake_reader[0][:2] == (JPEG, "image/jpeg")  # the stored photo was read

    result = client.get(f"/api/v1/prescriptions/{prescription_id}", headers=EARNER).json()
    assert result["status"] == "needs_review"
    assert result["prompt_version"] == "rx_v1"
    flags = [m["needs_review"] for m in result["extracted"]["medicines"]]
    assert flags == [False, True]  # the 0.4-confidence medicine is highlighted


def test_nothing_is_scheduled_before_approval(client, parent, fake_reader):
    upload(client, parent["id"])

    medicines = client.get(f"/api/v1/parents/{parent['id']}/medicines", headers=EARNER).json()

    assert medicines == []


def test_failed_extraction_is_marked_failed(client, parent, monkeypatch):
    monkeypatch.setattr(flow, "extract_prescription",
                        lambda image, media_type, related_id=None: (None, None))

    prescription_id = upload(client, parent["id"]).json()["id"]

    result = client.get(f"/api/v1/prescriptions/{prescription_id}", headers=EARNER).json()
    assert result["status"] == "failed"


def test_extraction_crash_is_marked_failed_not_raised(client, parent, monkeypatch):
    def broken(image, media_type, related_id=None):
        raise RuntimeError("boom")

    monkeypatch.setattr(flow, "extract_prescription", broken)

    prescription_id = upload(client, parent["id"]).json()["id"]

    assert client.get(f"/api/v1/prescriptions/{prescription_id}",
                      headers=EARNER).json()["status"] == "failed"


def test_rejected_while_it_was_being_read_stays_rejected(client, parent, fake_reader,
                                                         monkeypatch):
    read = flow.extract_prescription

    def reader_that_takes_a_while(image, media_type, related_id=None):
        client.post(f"/api/v1/prescriptions/{related_id}/reject", headers=EARNER)
        return read(image, media_type, related_id)

    monkeypatch.setattr(flow, "extract_prescription", reader_that_takes_a_while)

    prescription_id = upload(client, parent["id"]).json()["id"]

    saved = client.get(f"/api/v1/prescriptions/{prescription_id}", headers=EARNER).json()
    assert saved["status"] == "rejected"
    assert saved["extracted"] is None


def test_a_photo_is_read_once_even_if_two_try(client, parent, fake_reader):
    prescription_id = upload(client, parent["id"]).json()["id"]

    flow.run_extraction(uuid.UUID(prescription_id))  # the worker, a moment too late

    assert len(fake_reader) == 1


@pytest.mark.parametrize("data, content_type, expected", [
    (b"%PDF-1.4 a document", "application/pdf", 415),
    (b"%PDF-1.4 a document", "image/jpeg", 415),  # whatever it calls itself
    (b"", "image/jpeg", 400),
])
def test_bad_uploads_are_refused(client, parent, fake_reader, data, content_type, expected):
    assert upload(client, parent["id"], data, content_type).status_code == expected


def test_uploads_over_the_size_limit_are_refused(client, parent, fake_reader, monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "max_upload_bytes", 10)

    assert upload(client, parent["id"], b"x" * 11).status_code == 413


def test_strangers_cannot_upload_or_view(client, parent, fake_reader):
    prescription_id = upload(client, parent["id"]).json()["id"]

    assert upload(client, parent["id"], headers=STRANGER).status_code == 404
    assert client.get(f"/api/v1/prescriptions/{prescription_id}",
                      headers=STRANGER).status_code == 404
    assert client.get(f"/api/v1/prescriptions/{prescription_id}/file",
                      headers=STRANGER).status_code == 404


def test_photo_is_served_privately_to_the_family(client, parent, fake_reader):
    prescription_id = upload(client, parent["id"]).json()["id"]

    response = client.get(f"/api/v1/prescriptions/{prescription_id}/file", headers=EARNER)

    assert response.content == JPEG
    assert response.headers["cache-control"] == "private, no-store"


# --- Approval -----------------------------------------------------------------

def test_approval_creates_medicines_and_schedules(client, parent, fake_reader):
    prescription_id = upload(client, parent["id"]).json()["id"]

    response = approve(client, prescription_id, [DAILY, SOS, WEEKLY])

    assert response.status_code == 200
    by_name = {m["name"]: m for m in response.json()}
    daily = by_name["Amlodipine"]
    assert [(s["slot"], s["time_of_day"]) for s in daily["schedules"]] == [
        ("morning", "07:30:00"), ("night", "21:00:00")]  # the parent's own morning time
    assert daily["source"] == "prescription"
    start = date.fromisoformat(daily["start_date"])
    assert (date.fromisoformat(daily["end_date"]) - start).days == 29  # 30 days inclusive
    assert by_name["Paracetamol"]["schedules"] == []  # SOS: listed, never reminded
    assert by_name["Cholecalciferol"]["schedules"][0]["days_of_week"] == ["sunday"]

    after = client.get(f"/api/v1/prescriptions/{prescription_id}", headers=EARNER).json()
    assert after["status"] == "approved"
    assert after["approved_at"] is not None
    assert len(after["approved"]["medicines"]) == 3
    assert after["extracted"] is not None  # the AI's version is kept, to measure edits
    listed = client.get(f"/api/v1/parents/{parent['id']}/medicines", headers=EARNER).json()
    assert {m["name"] for m in listed} == {"Amlodipine", "Paracetamol", "Cholecalciferol"}


def test_the_same_approval_again_is_answered_and_changes_nothing(client, parent, fake_reader):
    # The first answer got lost on the way, so the earner taps "Approve" again.
    prescription_id = upload(client, parent["id"]).json()["id"]
    first = approve(client, prescription_id, [DAILY, SOS])

    again = approve(client, prescription_id, [DAILY, SOS])

    assert again.status_code == 200
    assert {m["id"] for m in again.json()} == {m["id"] for m in first.json()}
    saved = client.get(f"/api/v1/parents/{parent['id']}/medicines", headers=EARNER).json()
    assert len(saved) == 2


def test_an_approved_prescription_cannot_be_approved_differently(client, parent, fake_reader):
    prescription_id = upload(client, parent["id"]).json()["id"]
    approve(client, prescription_id, [DAILY])

    assert approve(client, prescription_id, [{**DAILY, "strength": "10 mg"}]).status_code == 409
    assert approve(client, prescription_id, [DAILY, SOS]).status_code == 409


def test_failed_extraction_can_still_be_approved_by_hand(client, parent, monkeypatch):
    monkeypatch.setattr(flow, "extract_prescription",
                        lambda image, media_type, related_id=None: (None, None))
    prescription_id = upload(client, parent["id"]).json()["id"]

    assert approve(client, prescription_id, [DAILY]).status_code == 200


@pytest.mark.parametrize("bad", [
    {**DAILY, "timings": []},                       # daily with no time
    {**SOS, "timings": ["morning"]},                # SOS with a reminder
    {**WEEKLY, "days_of_week": []},                 # weekly with no day
    {**DAILY, "days_of_week": ["monday"]},          # daily with a day
    {**DAILY, "timings": ["morning", "morning"]},   # same time twice
    {**DAILY, "units_per_dose": 0},                 # zero dose
    {**DAILY, "timings": ["evening"]},              # not a slot
])
def test_unworkable_schedules_are_refused(client, parent, fake_reader, bad):
    prescription_id = upload(client, parent["id"]).json()["id"]

    assert approve(client, prescription_id, [bad]).status_code == 422
    assert client.get(f"/api/v1/parents/{parent['id']}/medicines", headers=EARNER).json() == []


def test_approving_an_empty_list_is_refused(client, parent, fake_reader):
    prescription_id = upload(client, parent["id"]).json()["id"]

    assert approve(client, prescription_id, []).status_code == 422


def test_only_the_owner_can_approve(client, parent, fake_reader, db_session):
    # A caregiver in the same family can view, but not approve.
    client.get("/api/v1/families", headers=as_user("+919800000005"))  # creates the user
    from sqlalchemy import select

    from app.models import Parent, User

    caregiver = db_session.scalar(select(User).where(User.auth_uid == "dev:+919800000005"))
    family_id = db_session.get(Parent, parent["id"]).family_id
    db_session.add(FamilyMember(family_id=family_id, user_id=caregiver.id,
                                role=MemberRole.caregiver, name="Caregiver",
                                phone="+919800000005"))
    db_session.commit()
    prescription_id = upload(client, parent["id"]).json()["id"]
    caregiver_headers = as_user("+919800000005")

    assert client.get(f"/api/v1/prescriptions/{prescription_id}",
                      headers=caregiver_headers).status_code == 200
    assert approve(client, prescription_id, [DAILY], headers=caregiver_headers).status_code == 403


# --- Rejection ----------------------------------------------------------------

def test_rejected_prescription_cannot_be_approved(client, parent, fake_reader):
    prescription_id = upload(client, parent["id"]).json()["id"]

    rejected = client.post(f"/api/v1/prescriptions/{prescription_id}/reject", headers=EARNER)

    assert rejected.json()["status"] == "rejected"
    assert approve(client, prescription_id, [DAILY]).status_code == 409
    # Rejecting it again changes nothing.
    assert client.post(f"/api/v1/prescriptions/{prescription_id}/reject",
                       headers=EARNER).json()["status"] == "rejected"


def test_an_approved_prescription_cannot_be_rejected(client, parent, fake_reader):
    prescription_id = upload(client, parent["id"]).json()["id"]
    approve(client, prescription_id, [DAILY])

    assert client.post(f"/api/v1/prescriptions/{prescription_id}/reject",
                       headers=EARNER).status_code == 409


def test_prescriptions_are_listed_newest_first(client, parent, fake_reader):
    first = upload(client, parent["id"]).json()["id"]
    second = upload(client, parent["id"]).json()["id"]

    listed = client.get(f"/api/v1/parents/{parent['id']}/prescriptions", headers=EARNER).json()

    assert {p["id"] for p in listed} == {first, second}


# --- The safety check (S17) -----------------------------------------------------

def check(client, prescription_id, medicines, headers=EARNER):
    return client.post(f"/api/v1/prescriptions/{prescription_id}/check",
                       json={"medicines": medicines}, headers=headers)


def test_a_second_prescription_shows_changes_and_stops_the_old_ones(client, parent, fake_reader):
    first = upload(client, parent["id"]).json()["id"]
    old = {m["name"]: m["id"] for m in approve(client, first, [DAILY, WEEKLY]).json()}
    second = upload(client, parent["id"]).json()["id"]
    stronger = {**DAILY, "strength": "10 mg"}

    body = check(client, second, [stronger]).json()

    assert [(c["name"], c["status"], c["changes"]) for c in body["current"]] == [
        ("Amlodipine", "changed", ["strength: 5 mg → 10 mg"]), ("Cholecalciferol", "missing", [])]
    url = f"/api/v1/parents/{parent['id']}/medicines"
    assert len(client.get(url, headers=EARNER).json()) == 2  # checking changes nothing

    response = client.post(f"/api/v1/prescriptions/{second}/approve", headers=EARNER,
                           json={"medicines": [stronger], "stop_medicine_ids": [old["Amlodipine"]]})
    assert response.status_code == 200
    now = {(m["name"], m["strength"]) for m in client.get(url, headers=EARNER).json()}
    assert now == {("Amlodipine", "10 mg"), ("Cholecalciferol", "60000 IU")}
    decided = client.get(f"/api/v1/prescriptions/{second}", headers=EARNER).json()["approved"]
    assert decided["stopped_medicine_ids"] == [old["Amlodipine"]]


def test_a_recorded_allergy_must_be_confirmed(client, parent, fake_reader):
    client.post(f"/api/v1/parents/{parent['id']}/history", headers=EARNER,
                json={"kind": "allergy", "title": "Penicillin"})
    prescription_id = upload(client, parent["id"]).json()["id"]
    amoxicillin = {**DAILY, "name": "Amoxicillin"}

    body = check(client, prescription_id, [amoxicillin]).json()
    assert body["allergies"] == ["Penicillin"]
    assert body["warnings"][0]["medicine"] == "Amoxicillin"

    refused = approve(client, prescription_id, [amoxicillin])
    assert refused.status_code == 409 and "allergy" in refused.json()["detail"]
    confirmed = client.post(f"/api/v1/prescriptions/{prescription_id}/approve", headers=EARNER,
                            json={"medicines": [amoxicillin], "allergy_confirmed": True})
    assert confirmed.status_code == 200


def test_only_this_parents_current_medicines_can_be_stopped(client, parent, fake_reader):
    prescription_id = upload(client, parent["id"]).json()["id"]
    response = client.post(
        f"/api/v1/prescriptions/{prescription_id}/approve", headers=EARNER,
        json={"medicines": [DAILY],
              "stop_medicine_ids": ["00000000-0000-0000-0000-000000000001"]})
    assert response.status_code == 409


def test_only_the_family_can_run_the_check(client, parent, fake_reader):
    prescription_id = upload(client, parent["id"]).json()["id"]
    assert check(client, prescription_id, [DAILY], headers=STRANGER).status_code == 404
