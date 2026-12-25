"""Rules in the lab report flow (app/services/lab_flow.py), tested directly.

The end-to-end path through the API is in test_lab_reports_api.py.
"""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.config import get_settings
from app.models import LabReportKind, LabReportStatus, LabResult
from app.schemas import ApprovedLabResult
from app.services import lab_flow as flow
from app.services.lab_extraction import LabExtraction
from app.services.llm_client import CallRecord
from tests.factories import make_world

JPEG = b"\xff\xd8\xff\xe0fake-jpeg-bytes"


@pytest.fixture
def world(db_session, tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "upload_dir", str(tmp_path / "uploads"))
    return make_world(db_session)


def upload(db, world, kind=LabReportKind.lab_report, mime="image/jpeg", name="report.jpg"):
    return flow.save_upload(db, world.parent, world.user, JPEG, mime, kind, name)


def value(test="hba1c", number="7.2", unit="%"):
    return ApprovedLabResult(test=test, value=Decimal(number), unit=unit)


def reading_with(*results, is_lab=True):
    return LabExtraction(is_lab_report=is_lab, collected_on="2026-11-05", results=list(results),
                         other_tests=[], unreadable_parts=[])


def test_a_lab_report_must_be_a_photo_but_another_document_can_be_a_pdf():
    assert "application/pdf" not in flow.allowed_types(LabReportKind.lab_report)
    assert "application/pdf" in flow.allowed_types(LabReportKind.other)
    assert "image/jpeg" in flow.allowed_types(LabReportKind.other)


@pytest.mark.parametrize(("given", "shown"), [
    ("report.jpg", "report.jpg"),
    ("C:\\Users\\someone\\Downloads\\scan.pdf", "scan.pdf"),  # no folder path is kept
    ("/tmp/a/b.png", "b.png"),
    ("", "upload"),
    (None, "upload"),
    ("x" * 200 + ".jpg", "x" * 120),
])
def test_display_name_keeps_only_a_short_file_name(given, shown):
    assert flow.display_name(given) == shown


def test_uploads_are_stored_under_their_own_id(db_session, world):
    report = upload(db_session, world)
    other = upload(db_session, world, LabReportKind.other, "application/pdf", "summary.pdf")

    assert report.status == LabReportStatus.uploaded
    assert report.file_key == f"lab-reports/{report.id}.jpg"
    assert other.status == LabReportStatus.stored  # never read
    assert other.file_key.endswith(".pdf")


def test_extraction_is_saved_for_review(db_session, world, monkeypatch):
    report = upload(db_session, world)
    seen = []

    def reader(image, media_type, related_id=None):
        seen.append((image, media_type, related_id))
        return reading_with(), CallRecord(purpose="lab_extract", model="fake",
                                          prompt_version="lab_v1", status="ok", latency_ms=1)

    monkeypatch.setattr(flow, "extract_lab_report", reader)

    flow.run_extraction(report.id)
    db_session.refresh(report)

    assert seen == [(JPEG, "image/jpeg", report.id)]
    assert report.status == LabReportStatus.needs_review
    assert report.prompt_version == "lab_v1"
    assert report.extracted_json["collected_on"] == "2026-11-05"


def test_another_document_is_never_read(db_session, world, monkeypatch):
    other = upload(db_session, world, LabReportKind.other, "application/pdf", "summary.pdf")
    monkeypatch.setattr(flow, "extract_lab_report",
                        lambda *a, **k: pytest.fail("another document must not be read"))

    flow.run_extraction(other.id)
    db_session.refresh(other)

    assert other.status == LabReportStatus.stored


def test_a_report_rejected_while_it_is_read_stays_rejected(db_session, world, monkeypatch):
    report = upload(db_session, world)

    def reader(image, media_type, related_id=None):
        flow.reject(db_session, report)  # the earner rejects it meanwhile
        return reading_with(), CallRecord(purpose="lab_extract", model="fake",
                                          prompt_version="lab_v1", status="ok", latency_ms=1)

    monkeypatch.setattr(flow, "extract_lab_report", reader)

    flow.run_extraction(report.id)
    db_session.refresh(report)

    assert report.status == LabReportStatus.rejected
    assert report.extracted_json is None


def test_review_flags_mark_unsure_impossible_and_repeated_values():
    extracted = {"is_lab_report": True, "results": [
        {"test": "hba1c", "value": 7.2, "unit": "%", "confidence": 0.95},
        {"test": "glucose_fasting", "value": 6.1, "unit": "mg/dL", "confidence": 0.95},
        {"test": "tsh", "value": 2.1, "unit": "mIU/L", "confidence": 0.5},
        {"test": "urea", "value": 29.8, "unit": "mg/dL", "confidence": 0.95},
        {"test": "urea", "value": 13.9, "unit": "mg/dL", "confidence": 0.95},
    ]}

    flagged = flow.with_review_flags(extracted)

    assert [r["needs_review"] for r in flagged["results"]] == [False, True, True, True, True]
    assert flow.with_review_flags(None) is None


def needs_review_report(db, world):
    report = upload(db, world)
    report.status = LabReportStatus.needs_review
    db.commit()
    return report


def test_approval_creates_the_values(db_session, world):
    report = needs_review_report(db_session, world)

    created = flow.approve(db_session, report, world.parent, world.user, date(2026, 11, 5),
                           [value(), value("glucose_fasting", "126", "mg/dL")])

    assert [r.test_key for r in created] == ["hba1c", "glucose_fasting"]
    assert report.status == LabReportStatus.approved
    assert report.approved_by == world.user.id
    assert report.approved_json["collected_on"] == "2026-11-05"
    assert report.approved_json["results"][0]["value"] == "7.2"  # a decimal, kept exact


def test_a_sample_date_after_today_is_refused(db_session, world):
    report = needs_review_report(db_session, world)
    tomorrow = flow.today_for(world.parent) + timedelta(days=1)

    with pytest.raises(flow.FlowError, match="after today"):
        flow.approve(db_session, report, world.parent, world.user, tomorrow, [value()])


def test_a_value_already_recorded_for_that_day_is_refused(db_session, world):
    first = needs_review_report(db_session, world)
    flow.approve(db_session, first, world.parent, world.user, date(2026, 11, 5), [value()])
    again = needs_review_report(db_session, world)  # the same report uploaded again

    with pytest.raises(flow.FlowError, match="Already recorded for 05 Nov 2026: HbA1c"):
        flow.approve(db_session, again, world.parent, world.user, date(2026, 11, 5),
                     [value(), value("urea", "30", "mg/dL")])

    assert db_session.query(LabResult).count() == 1  # nothing from the second approval


@pytest.mark.parametrize("state", [LabReportStatus.uploaded, LabReportStatus.extracting,
                                   LabReportStatus.approved, LabReportStatus.rejected,
                                   LabReportStatus.stored])
def test_only_a_report_waiting_for_review_can_be_approved(db_session, world, state):
    report = upload(db_session, world)
    report.status = state
    db_session.commit()

    with pytest.raises(flow.FlowError):
        flow.approve(db_session, report, world.parent, world.user, date(2026, 11, 5), [value()])


def test_a_failed_reading_can_still_be_approved_by_hand(db_session, world):
    report = upload(db_session, world)
    report.status = LabReportStatus.failed
    db_session.commit()

    created = flow.approve(db_session, report, world.parent, world.user, date(2026, 11, 5),
                           [value()])

    assert len(created) == 1


def test_an_approved_or_stored_report_cant_be_rejected(db_session, world):
    other = upload(db_session, world, LabReportKind.other, "application/pdf", "summary.pdf")
    with pytest.raises(flow.FlowError):
        flow.reject(db_session, other)

    report = upload(db_session, world)
    report.status = LabReportStatus.needs_review
    db_session.commit()
    flow.approve(db_session, report, world.parent, world.user, date(2026, 11, 5), [value()])
    with pytest.raises(flow.FlowError):
        flow.reject(db_session, report)


def test_rejecting_twice_changes_nothing(db_session, world):
    report = upload(db_session, world)
    flow.reject(db_session, report)  # also while it is still being read
    flow.reject(db_session, report)

    assert report.status == LabReportStatus.rejected
