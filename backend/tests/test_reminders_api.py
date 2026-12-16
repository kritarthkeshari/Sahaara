"""Dashboard API: a day's doses and the family's alerts."""

from datetime import date, time

from app.models import Alert, AlertKind
from app.services import reminders
from app.services.messaging import DryRunGateway
from tests.conftest import as_user
from tests.factories import OWNER_PHONE, add_medicine, local, make_world

DAY = date(2026, 12, 17)
OWNER = as_user(OWNER_PHONE)
STRANGER = as_user("+919800000099")


def setup_day(db):
    w = make_world(db)
    add_medicine(db, w.parent, "Amlodipine", {"morning": time(8, 0), "night": time(21, 0)},
                 start=DAY)
    reminders.run_tick(db, DryRunGateway(), local(DAY, 0, 5))
    reminders.run_tick(db, DryRunGateway(), local(DAY, 8, 0))
    return w


def test_doses_of_a_day_with_their_status(client, db_session):
    w = setup_day(db_session)

    response = client.get(f"/api/v1/parents/{w.parent.id}/dose-events?day={DAY}", headers=OWNER)

    assert response.status_code == 200
    doses = response.json()
    assert [(d["medicine_name"], d["slot"], d["status"]) for d in doses] == [
        ("Amlodipine", "morning", "reminded"), ("Amlodipine", "night", "scheduled")]


def test_other_days_are_separate(client, db_session):
    w = setup_day(db_session)

    next_day = client.get(f"/api/v1/parents/{w.parent.id}/dose-events?day=2026-12-18",
                          headers=OWNER)

    assert next_day.json() == []


def test_strangers_cannot_see_doses_or_alerts(client, db_session):
    w = setup_day(db_session)

    assert client.get(f"/api/v1/parents/{w.parent.id}/dose-events",
                      headers=STRANGER).status_code == 404
    assert client.get(f"/api/v1/families/{w.family.id}/alerts",
                      headers=STRANGER).status_code == 404


def add_alert(db, w):
    alert = Alert(family_id=w.family.id, parent_id=w.parent.id, kind=AlertKind.missed_dose,
                  details={"medicines": ["Amlodipine 5 mg"], "local_time": "08:00"})
    db.add(alert)
    db.commit()
    return alert


def test_alerts_are_listed_and_can_be_acknowledged(client, db_session):
    w = make_world(db_session)
    alert = add_alert(db_session, w)

    listed = client.get(f"/api/v1/families/{w.family.id}/alerts?only_open=true",
                        headers=OWNER).json()
    assert [a["id"] for a in listed] == [str(alert.id)]

    acked = client.post(f"/api/v1/alerts/{alert.id}/acknowledge", headers=OWNER).json()
    assert acked["status"] == "acknowledged"
    again = client.post(f"/api/v1/alerts/{alert.id}/acknowledge", headers=OWNER).json()
    assert again["acknowledged_at"] == acked["acknowledged_at"]  # the first one is kept
    assert client.get(f"/api/v1/families/{w.family.id}/alerts?only_open=true",
                      headers=OWNER).json() == []
    assert len(client.get(f"/api/v1/families/{w.family.id}/alerts", headers=OWNER).json()) == 1


def test_strangers_cannot_acknowledge(client, db_session):
    w = make_world(db_session)
    alert = add_alert(db_session, w)

    assert client.post(f"/api/v1/alerts/{alert.id}/acknowledge",
                       headers=STRANGER).status_code == 404
