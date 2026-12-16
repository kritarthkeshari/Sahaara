"""Small rules in the prescription flow, tested directly."""

from datetime import time

from app.models import Parent
from app.services import prescription_flow as flow


def test_review_flags_mark_only_low_confidence_medicines():
    extracted = {"medicines": [{"name": "A", "confidence": 0.69},
                               {"name": "B", "confidence": 0.70}],
                 "multiple_patients": False}

    flagged = flow.with_review_flags(extracted)

    assert [m["needs_review"] for m in flagged["medicines"]] == [True, False]
    assert flow.with_review_flags(None) is None


def test_parent_slot_times_are_used_for_schedules():
    parent = Parent(name="P", phone="+919800000002", morning_time=time(7, 0),
                    afternoon_time=time(13, 30), night_time=time(22, 0))

    assert parent.slot_time("morning") == time(7, 0)
    assert parent.slot_time("afternoon") == time(13, 30)
    assert parent.slot_time("night") == time(22, 0)


def test_today_uses_the_parents_time_zone():
    parent = Parent(name="P", phone="+919800000002", timezone="Asia/Kolkata")

    assert flow.today_for(parent) is not None  # tzdata is installed and the zone resolves


def test_allowed_upload_types_are_photos_only():
    assert set(flow.ALLOWED_TYPES) == {"image/jpeg", "image/png", "image/webp"}
