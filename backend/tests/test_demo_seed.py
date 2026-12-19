"""The synthetic demo family (app/services/demo_seed.py)."""

from datetime import UTC, datetime

from app.models import (
    ConsentStatus,
    DoseEvent,
    Family,
    OutboundMessage,
    Parent,
    StockEntry,
)
from app.services import demo_seed, stock
from tests.conftest import as_user

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=UTC)  # 17:30 in Kolkata


def test_seed_creates_a_family_with_three_logins(client, db_session):
    demo_seed.seed(db_session, NOW)

    for phone, role in ((demo_seed.EARNER_PHONE, "earner"),
                        (demo_seed.CAREGIVER_PHONE, "caregiver"),
                        (demo_seed.PARENT_PHONE, "parent")):
        roles = client.get("/api/v1/me", headers=as_user(phone)).json()["roles"]
        assert [(r["role"], r["family_name"]) for r in roles] == [(role, "Demo family")]


def test_seed_adds_past_history_and_stock_but_sends_nothing(db_session):
    result = demo_seed.seed(db_session, NOW)

    events = db_session.query(DoseEvent).all()
    assert result["history_doses_added"] == len(events) > 0
    first_today = datetime(2026, 12, 18, 18, 30, tzinfo=UTC)  # 19 Dec 00:00 in Kolkata
    assert all(e.scheduled_at < first_today for e in events)  # today is left to the worker
    parent = db_session.query(Parent).one()
    for medicine in demo_seed.active_medicines(db_session, parent):
        assert stock.balance(db_session, medicine.id) is not None
    assert db_session.query(OutboundMessage).count() == 0


def test_running_it_again_adds_nothing(db_session):
    demo_seed.seed(db_session, NOW)
    counts = (db_session.query(DoseEvent).count(), db_session.query(StockEntry).count())

    again = demo_seed.seed(db_session, NOW)

    assert (again["history_doses_added"], again["stock_started_for"]) == (0, 0)
    assert (db_session.query(DoseEvent).count(),
            db_session.query(StockEntry).count()) == counts
    assert db_session.query(Family).count() == 1


def test_an_existing_parents_consent_is_never_changed(db_session):
    demo_seed.seed(db_session, NOW)
    parent = db_session.query(Parent).one()
    parent.consent_status = ConsentStatus.refused  # they said STOP
    db_session.commit()

    demo_seed.seed(db_session, NOW)

    assert parent.consent_status == ConsentStatus.refused
