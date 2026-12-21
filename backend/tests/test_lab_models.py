"""The lab_reports and lab_results tables (app/models/lab.py), on the migrated test database."""

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import (
    LabReport,
    LabReportKind,
    LabReportStatus,
    LabResult,
    LlmCall,
    LlmCallStatus,
    LlmPurpose,
)
from tests.factories import make_world


def make_report(db, world, kind=LabReportKind.lab_report) -> LabReport:
    report = LabReport(parent_id=world.parent.id, uploaded_by=world.user.id, kind=kind,
                       file_name="report.jpg", file_key="lab-reports/x.jpg",
                       mime_type="image/jpeg")
    db.add(report)
    db.flush()
    return report


def make_result(report, test_key="hba1c", value="7.2", collected_on=date(2026, 11, 5)
                ) -> LabResult:
    return LabResult(parent_id=report.parent_id, report_id=report.id, test_key=test_key,
                     value=Decimal(value), unit="%", ref_low=Decimal("4.0"),
                     ref_high=Decimal("5.6"), collected_on=collected_on)


def test_a_new_report_starts_as_uploaded(db_session):
    world = make_world(db_session)

    report = make_report(db_session, world)
    db_session.refresh(report)

    assert report.status == LabReportStatus.uploaded
    assert report.created_at is not None
    assert report.extracted_json is None and report.approved_by is None


def test_another_document_can_be_stored_without_being_read(db_session):
    world = make_world(db_session)

    report = make_report(db_session, world, kind=LabReportKind.other)
    report.status = LabReportStatus.stored
    db_session.flush()
    db_session.refresh(report)

    assert (report.kind, report.status) == (LabReportKind.other, LabReportStatus.stored)


def test_values_keep_three_decimals_as_printed(db_session):
    world = make_world(db_session)
    report = make_report(db_session, world)

    result = make_result(report, test_key="tsh", value="0.005")
    db_session.add(result)
    db_session.flush()
    db_session.refresh(result)

    assert result.value == Decimal("0.005")


def test_the_same_test_on_the_same_day_cant_be_counted_twice(db_session):
    world = make_world(db_session)
    first, second = make_report(db_session, world), make_report(db_session, world)
    db_session.add(make_result(first))
    db_session.flush()

    with pytest.raises(IntegrityError), db_session.begin_nested():
        db_session.add(make_result(second))  # the same report uploaded again
        db_session.flush()

    # Another day, or another test, is fine.
    db_session.add_all([make_result(second, collected_on=date(2026, 12, 5)),
                        make_result(second, test_key="glucose_fasting", value="126")])
    db_session.flush()


def test_lab_extract_is_a_recorded_llm_purpose(db_session):
    # The migration added the enum value: a call record for a lab report can be saved.
    call = LlmCall(purpose=LlmPurpose.lab_extract, model="claude-haiku-5-5",
                   prompt_version="lab_v1", status=LlmCallStatus.ok, latency_ms=900)
    db_session.add(call)
    db_session.flush()
    db_session.refresh(call)

    assert call.purpose == LlmPurpose.lab_extract
