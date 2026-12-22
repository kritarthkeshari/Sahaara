"""The date rules and stopping a medicine (app/services/medical_history.py)."""

from datetime import UTC, date, datetime, time

import pytest

from app.models import (
    Alert,
    AlertKind,
    AlertStatus,
    DoseEvent,
    DoseStatus,
)
from app.services import medical_history as rules
from app.services import reminders
from tests.factories import add_medicine, local, make_dose, make_world

TODAY = date(2026, 12, 22)
NOW = datetime(2026, 12, 22, 4, 0, tzinfo=UTC)  # 09:30 in Kolkata


@pytest.mark.parametrize("value", ["2015", "2015-03", "2015-03-10", "2024-02-29", "2026",
                                   "2026-12", "2026-12-22"])
def test_a_year_a_month_or_a_day_is_kept_as_written(value):
    assert rules.check_partial_date(value, TODAY) == value


@pytest.mark.parametrize(("value", "problem"), [
    ("15", "write the date"), ("2015/03", "write the date"), ("about 2015", "write the date"),
    ("2015-13", "real date"), ("2023-02-29", "real date"),
    ("1899", "1900 or later"), ("2027", "future"), ("2026-12-23", "future"),
])
def test_other_dates_are_refused(value, problem):
    with pytest.raises(ValueError, match=problem):
        rules.check_partial_date(value, TODAY)


@pytest.mark.parametrize(("since", "until", "wrong"), [
    ("2015", "2014", True), ("2015-06", "2015-05", True),
    ("2015-06", "2015", False),  # some time in the same year: possible
    ("2015", "2015-01", False), ("2015", None, False), (None, "2015", False),
])
def test_the_end_cant_come_before_the_start(since, until, wrong):
    assert rules.ends_before_start(since, until) is wrong


def test_stopping_removes_unsent_doses_and_creates_no_more(db_session):
    world = make_world(db_session)
    medicine = add_medicine(db_session, world.parent, "Amlodipine", {"night": time(21, 0)},
                            date(2026, 12, 1))
    taken = make_dose(db_session, world.parent, medicine, local(date(2026, 12, 21), 21),
                      DoseStatus.taken)
    asked = make_dose(db_session, world.parent, medicine, local(TODAY, 8), DoseStatus.reminded)
    make_dose(db_session, world.parent, medicine, local(TODAY, 21), DoseStatus.scheduled)

    rules.stop_medicine(db_session, medicine, world.parent, world.user, NOW)

    # The past stays, and a question already asked can still be answered.
    assert {d.id for d in db_session.query(DoseEvent)} == {taken.id, asked.id}
    assert (medicine.active, medicine.end_date) == (False, TODAY)
    assert reminders.create_dose_events(db_session, NOW) == 0


def test_stopping_closes_the_low_stock_alert_of_that_medicine_only(db_session):
    world = make_world(db_session)
    alerts = {}
    for name in ("Amlodipine", "Metformin"):
        medicine = add_medicine(db_session, world.parent, name, {"night": time(21, 0)},
                                date(2026, 12, 1))
        alert = Alert(family_id=world.family.id, parent_id=world.parent.id,
                      kind=AlertKind.low_stock, details={"medicine_id": str(medicine.id)})
        db_session.add(alert)
        db_session.commit()
        alerts[name] = (medicine, alert)

    rules.stop_medicine(db_session, alerts["Amlodipine"][0], world.parent, world.user, NOW)

    assert alerts["Amlodipine"][1].status == AlertStatus.acknowledged
    assert alerts["Amlodipine"][1].resolution == "stopped"
    assert alerts["Metformin"][1].status == AlertStatus.open
