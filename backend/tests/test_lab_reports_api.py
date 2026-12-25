"""Lab report upload -> reading -> review -> approve/reject, end to end (S14).

Claude is replaced by a fake reader, so no API calls and no cost. The key
promise tested here is the guardrail: no value reaches the results (and so a
chart) until the family owner approves.
"""

import uuid
from datetime import UTC, datetime

import pytest

from app.models import LabReport
from app.services import lab_flow as flow
from app.services.lab_extraction import ExtractedResult, LabExtraction
from app.services.llm_client import CallRecord
from tests.conftest import as_user
from tests.factories import CAREGIVER_PHONE, OWNER_PHONE, PARENT_PHONE, login, make_world

JPEG = b"\xff\xd8\xff\xe0fake-jpeg-bytes"
PDF = b"%PDF-1.4 fake"
EARNER = as_user(OWNER_PHONE)
STRANGER = as_user("+919800000099")


def ai_result(**overrides):
    values = {"test": "hba1c", "name_on_report": "Glycosylated Haemoglobin (HbA1c)",
              "value": 7.2, "unit": "%", "ref_low": 4.0, "ref_high": 5.6, "confidence": 0.9}
    return ExtractedResult(**{**values, **overrides})


@pytest.fixture
def fake_reader(monkeypatch):
    """Replace Claude: two values, one of them impossible (a mmol/L sugar read as mg/dL)."""
    calls = []

    def reader(image, media_type, related_id=None):
        calls.append((image, media_type))
        reading = LabExtraction(
            is_lab_report=True, collected_on="2026-11-05",
            results=[ai_result(), ai_result(test="glucose_fasting", name_on_report="FBS",
                                            value=6.1, unit="mg/dL", ref_low=70, ref_high=100)],
            other_tests=["Estimated Average Glucose (eAG)"], unreadable_parts=[])
        return reading, CallRecord(purpose="lab_extract", model="fake", prompt_version="lab_v1",
                                   status="ok", latency_ms=1)

    monkeypatch.setattr(flow, "extract_lab_report", reader)
    return calls


@pytest.fixture
def world(db_session):
    return make_world(db_session)


def upload(client, parent_id, data=JPEG, content_type="image/jpeg", kind="lab_report",
           headers=EARNER, name="report.jpg"):
    return client.post(f"/api/v1/parents/{parent_id}/lab-reports", headers=headers,
                       data={"kind": kind}, files={"file": (name, data, content_type)})


def approve(client, report_id, results, collected_on="2026-11-05", headers=EARNER):
    return client.post(f"/api/v1/lab-reports/{report_id}/approve", headers=headers,
                       json={"collected_on": collected_on, "results": results})


HBA1C = {"test": "hba1c", "value": 7.2, "unit": "%", "ref_low": 4.0, "ref_high": 5.6}
FASTING = {"test": "glucose_fasting", "value": 126, "unit": "mg/dL", "ref_low": 70,
           "ref_high": 100}


# --- Upload and reading -----------------------------------------------------------

def test_upload_then_reading_waits_for_review(client, world, fake_reader):
    response = upload(client, world.parent.id)

    assert response.status_code == 202
    report_id = response.json()["id"]
    assert fake_reader == [(JPEG, "image/jpeg")]  # the stored photo was read

    report = client.get(f"/api/v1/lab-reports/{report_id}", headers=EARNER).json()
    assert report["status"] == "needs_review"
    assert report["file_name"] == "report.jpg"
    assert report["prompt_version"] == "lab_v1"
    flags = [r["needs_review"] for r in report["extracted"]["results"]]
    assert flags == [False, True]  # the impossible sugar is highlighted


def test_nothing_reaches_the_results_before_approval(client, world, fake_reader):
    upload(client, world.parent.id)

    results = client.get(f"/api/v1/parents/{world.parent.id}/lab-results", headers=EARNER)

    assert results.status_code == 200
    assert results.json() == []


def test_a_failed_reading_is_marked_failed(client, world, monkeypatch):
    monkeypatch.setattr(flow, "extract_lab_report", lambda image, media_type, related_id=None: (
        None, CallRecord(purpose="lab_extract", model="fake", prompt_version="lab_v1",
                         status="invalid_output", latency_ms=1)))

    report_id = upload(client, world.parent.id).json()["id"]

    assert client.get(f"/api/v1/lab-reports/{report_id}", headers=EARNER).json()["status"] == \
        "failed"


def test_another_document_is_stored_and_never_read(client, world, fake_reader):
    response = upload(client, world.parent.id, PDF, "application/pdf", kind="other",
                      name="discharge.pdf")

    assert response.status_code == 202
    assert response.json()["status"] == "stored"
    assert response.json()["kind"] == "other"
    assert fake_reader == []


@pytest.mark.parametrize(("data", "content_type", "kind", "expected"), [
    (PDF, "application/pdf", "lab_report", 415),  # a lab report must be a photo
    (b"text", "text/plain", "other", 415),
    (b"", "image/jpeg", "lab_report", 400),
    (JPEG, "image/jpeg", "prescription", 422),  # not a kind
])
def test_bad_uploads_are_refused(client, world, fake_reader, data, content_type, kind, expected):
    assert upload(client, world.parent.id, data, content_type, kind).status_code == expected


def test_uploads_over_the_size_limit_are_refused(client, world, fake_reader, monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "max_upload_bytes", 10)

    assert upload(client, world.parent.id, JPEG + b"more").status_code == 413


def test_the_file_is_served_privately_to_the_family(client, world, fake_reader):
    report_id = upload(client, world.parent.id).json()["id"]

    response = client.get(f"/api/v1/lab-reports/{report_id}/file", headers=EARNER)

    assert response.status_code == 200
    assert response.content == JPEG
    assert response.headers["cache-control"] == "private, no-store"
    assert client.get(f"/api/v1/lab-reports/{report_id}/file",
                      headers=STRANGER).status_code == 404


# --- Who can do what ----------------------------------------------------------------

def test_a_caregiver_can_upload_and_view_but_not_approve(client, world, db_session, fake_reader):
    login(db_session, world.caregiver)
    caregiver = as_user(CAREGIVER_PHONE)

    report_id = upload(client, world.parent.id, headers=caregiver).json()["id"]

    assert client.get(f"/api/v1/lab-reports/{report_id}", headers=caregiver).status_code == 200
    assert approve(client, report_id, [HBA1C], headers=caregiver).status_code == 403
    assert client.post(f"/api/v1/lab-reports/{report_id}/reject",
                       headers=caregiver).status_code == 403


def test_the_parent_and_strangers_cant_see_lab_reports(client, world, db_session, fake_reader):
    login(db_session, world.parent)
    report_id = upload(client, world.parent.id).json()["id"]

    for headers in (as_user(PARENT_PHONE), STRANGER):
        assert upload(client, world.parent.id, headers=headers).status_code == 404
        assert client.get(f"/api/v1/lab-reports/{report_id}", headers=headers).status_code == 404
        assert client.get(f"/api/v1/parents/{world.parent.id}/lab-results",
                          headers=headers).status_code == 404


# --- Approval -------------------------------------------------------------------------

def test_approval_saves_the_values_with_their_labels(client, world, fake_reader):
    report_id = upload(client, world.parent.id).json()["id"]

    response = approve(client, report_id, [HBA1C, FASTING])

    assert response.status_code == 200
    report = client.get(f"/api/v1/lab-reports/{report_id}", headers=EARNER).json()
    assert report["status"] == "approved"
    results = client.get(f"/api/v1/parents/{world.parent.id}/lab-results", headers=EARNER).json()
    assert [(r["test"], r["value"], r["position"], r["charted"]) for r in results] == [
        ("hba1c", 7.2, "above", True), ("glucose_fasting", 126.0, "above", True)]
    assert results[0]["name"] == "HbA1c"
    assert results[0]["collected_on"] == "2026-11-05"


def test_results_are_oldest_first_and_other_units_are_not_charted(client, world, fake_reader):
    later = upload(client, world.parent.id).json()["id"]
    earlier = upload(client, world.parent.id).json()["id"]
    approve(client, later, [HBA1C], collected_on="2026-12-01")
    approve(client, earlier, [{"test": "glucose_fasting", "value": 7.8, "unit": "mmol/L"},
                              HBA1C], collected_on="2026-10-01")

    results = client.get(f"/api/v1/parents/{world.parent.id}/lab-results", headers=EARNER).json()

    assert [(r["collected_on"], r["test"]) for r in results] == [
        ("2026-10-01", "hba1c"), ("2026-10-01", "glucose_fasting"), ("2026-12-01", "hba1c")]
    assert [r["charted"] for r in results] == [True, False, True]  # mmol/L is listed only
    assert results[1]["position"] == "no_range"


def test_the_same_approval_again_is_answered_and_changes_nothing(client, world, fake_reader):
    report_id = upload(client, world.parent.id).json()["id"]
    first = approve(client, report_id, [HBA1C])

    again = approve(client, report_id, [HBA1C])  # the first answer got lost on the way

    assert again.status_code == 200 and again.json() == first.json()
    results = client.get(f"/api/v1/parents/{world.parent.id}/lab-results", headers=EARNER).json()
    assert len(results) == 1


def test_cannot_approve_differently_or_after_rejecting(client, world, fake_reader):
    first = upload(client, world.parent.id).json()["id"]
    second = upload(client, world.parent.id).json()["id"]
    assert approve(client, first, [HBA1C]).status_code == 200

    assert approve(client, first, [{**HBA1C, "value": 6.1}]).status_code == 409
    assert client.post(f"/api/v1/lab-reports/{first}/reject", headers=EARNER).status_code == 409
    assert client.post(f"/api/v1/lab-reports/{second}/reject", headers=EARNER).json()[
        "status"] == "rejected"
    assert approve(client, second, [HBA1C]).status_code == 409


def test_the_same_values_cant_be_counted_twice(client, world, fake_reader):
    first = upload(client, world.parent.id).json()["id"]
    again = upload(client, world.parent.id).json()["id"]
    approve(client, first, [HBA1C])

    response = approve(client, again, [HBA1C])

    assert response.status_code == 409
    assert "Already recorded" in response.json()["detail"]


def test_a_sample_date_in_the_future_is_refused(client, world, fake_reader):
    report_id = upload(client, world.parent.id).json()["id"]

    assert approve(client, report_id, [HBA1C], collected_on="2999-01-01").status_code == 409


@pytest.mark.parametrize("bad", [
    {**HBA1C, "value": 0},  # not a positive number
    {**HBA1C, "value": 7.2345},  # more decimals than printed values have
    {**HBA1C, "unit": " "},
    {**HBA1C, "ref_low": 6.0, "ref_high": 4.0},
    {**HBA1C, "test": "estimated_average_glucose"},  # not a tracked test
])
def test_values_that_cant_be_right_are_refused(client, world, fake_reader, bad):
    report_id = upload(client, world.parent.id).json()["id"]

    assert approve(client, report_id, [bad]).status_code == 422


def test_a_test_listed_twice_or_an_empty_list_is_refused(client, world, fake_reader):
    report_id = upload(client, world.parent.id).json()["id"]

    twice = approve(client, report_id, [HBA1C, {**HBA1C, "value": 8.1}])

    assert twice.status_code == 422
    assert "listed twice: HbA1c" in twice.text
    assert approve(client, report_id, []).status_code == 422


def test_reports_are_listed_newest_first(client, world, db_session, fake_reader):
    first = upload(client, world.parent.id, name="first.jpg").json()["id"]
    second = upload(client, world.parent.id, PDF, "application/pdf", kind="other",
                    name="second.pdf").json()["id"]
    # In one test transaction both rows get the same now(): make the first one older.
    db_session.get(LabReport, uuid.UUID(first)).created_at = datetime(2026, 11, 1, tzinfo=UTC)
    db_session.commit()

    listed = client.get(f"/api/v1/parents/{world.parent.id}/lab-reports", headers=EARNER).json()

    assert [r["id"] for r in listed] == [second, first]


def test_tracked_tests_are_listed_with_their_chart_units(client, world):
    tests = client.get("/api/v1/lab-tests", headers=EARNER).json()

    assert len(tests) == 17
    assert tests[0] == {"key": "hba1c", "name": "HbA1c", "unit": "%"}
    assert {"key": "tsh", "name": "TSH (thyroid)", "unit": "µIU/mL"} in tests
