"""Marking doses taken from the app (S10) and the adherence chart's data."""

from datetime import UTC, datetime, time, timedelta

import pytest

from app.models import DoseStatus
from app.services import doses
from tests.conftest import as_user
from tests.factories import (
    CAREGIVER_PHONE,
    KOLKATA,
    OWNER_PHONE,
    PARENT_PHONE,
    add_medicine,
    local,
    login,
    make_dose,
    make_world,
)


def setup(db, status=DoseStatus.reminded, hours_from_now=-1):
    w = make_world(db)
    login(db, w.caregiver)
    login(db, w.parent)
    today = datetime.now(KOLKATA).date()
    medicine = add_medicine(db, w.parent, "Amlodipine", {"morning": time(8, 0)},
                            start=today - timedelta(days=30))
    at = datetime.now(UTC) + timedelta(hours=hours_from_now)
    return w, medicine, make_dose(db, w.parent, medicine, at, status=status)


def confirm(client, dose, phone):
    return client.post(f"/api/v1/dose-events/{dose.id}/confirm", headers=as_user(phone))


@pytest.mark.parametrize(("phone", "via"), [(PARENT_PHONE, "web_parent"),
                                            (CAREGIVER_PHONE, "web_caregiver"),
                                            (OWNER_PHONE, "web_earner")])
def test_each_role_can_mark_a_dose_taken_and_it_records_who(client, db_session, phone, via):
    _, _, dose = setup(db_session)

    response = confirm(client, dose, phone)

    assert response.status_code == 200
    assert (response.json()["status"], response.json()["confirmed_via"]) == ("taken", via)


def test_the_first_confirmation_is_kept(client, db_session):
    w, _, dose = setup(db_session)

    confirm(client, dose, CAREGIVER_PHONE)
    again = confirm(client, dose, PARENT_PHONE)

    assert again.json()["confirmed_via"] == "web_caregiver"
    db_session.refresh(dose)  # changed by the API's own session
    assert dose.confirmed_by == w.caregiver.user_id


def test_a_dose_can_be_given_up_to_an_hour_early_but_not_more(client, db_session):
    w, medicine, soon = setup(db_session, status=DoseStatus.scheduled, hours_from_now=0.5)
    later = make_dose(db_session, w.parent, medicine, datetime.now(UTC) + timedelta(hours=3),
                      status=DoseStatus.scheduled)

    assert confirm(client, soon, CAREGIVER_PHONE).json()["status"] == "taken"
    too_early = confirm(client, later, CAREGIVER_PHONE)
    assert too_early.status_code == 409
    db_session.refresh(later)
    assert later.status == DoseStatus.scheduled


def test_strangers_cannot_mark_doses(client, db_session):
    _, _, dose = setup(db_session)

    assert confirm(client, dose, "+919800000099").status_code == 404


def test_unknown_channels_are_refused(db_session):
    _, _, dose = setup(db_session)

    with pytest.raises(ValueError):
        doses.mark_taken(db_session, [dose], datetime.now(UTC), via="carrier_pigeon")


def test_adherence_counts_each_day_in_the_parents_time_zone(client, db_session):
    w = make_world(db_session)
    today = datetime.now(KOLKATA).date()
    yesterday = today - timedelta(days=1)
    medicine = add_medicine(db_session, w.parent, "Amlodipine", {"morning": time(8, 0)},
                            start=today - timedelta(days=30))
    for day, hour, status in ((yesterday, 8, DoseStatus.taken),
                              (yesterday, 21, DoseStatus.unconfirmed),
                              (yesterday, 22, DoseStatus.skipped),
                              (today, 0, DoseStatus.taken),  # 00:00 IST is still today
                              (today, 23, DoseStatus.scheduled)):
        make_dose(db_session, w.parent, medicine, local(day, hour), status=status)

    days = client.get(f"/api/v1/parents/{w.parent.id}/adherence?days=3",
                      headers=as_user(OWNER_PHONE)).json()

    assert [d["day"] for d in days] == [str(today - timedelta(days=2)), str(yesterday),
                                        str(today)]
    assert days[0] == {"day": str(today - timedelta(days=2)), "taken": 0, "missed": 0,
                       "not_sent": 0, "pending": 0}
    assert (days[1]["taken"], days[1]["missed"], days[1]["not_sent"]) == (1, 1, 1)
    assert (days[2]["taken"], days[2]["pending"]) == (1, 1)
