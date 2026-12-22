"""Medicine stock (S11): the ledger, days left, the low-stock rule and its API."""

from datetime import date, time, timedelta
from decimal import Decimal

from app.models import (
    Alert,
    AlertKind,
    AlertStatus,
    DoseStatus,
    Frequency,
    OutboundMessage,
    StockEntry,
)
from app.services import doses, stock
from tests.conftest import as_user
from tests.factories import (
    CAREGIVER_PHONE,
    OWNER_PHONE,
    PARENT_PHONE,
    add_medicine,
    local,
    login,
    make_dose,
    make_world,
)

DAY = date(2026, 12, 17)
NOW = local(DAY, 9, 0)


def twice_daily(db, w, units_per_dose=None):
    medicine = add_medicine(db, w.parent, "Metformin",
                            {"morning": time(8, 0), "night": time(21, 0)}, start=DAY)
    medicine.units_per_dose = units_per_dose
    db.commit()
    return medicine


def take(db, w, medicine, hour):
    """A dose at `hour` on DAY, marked taken on Telegram."""
    dose = make_dose(db, w.parent, medicine, local(DAY, hour))
    doses.mark_taken(db, [dose], local(DAY, hour, 5), via="telegram")
    return dose


# --- Rules ---------------------------------------------------------------------------------

def test_daily_use_comes_from_the_schedule(db_session):
    w = make_world(db_session)
    weekly = add_medicine(db_session, w.parent, "Vitamin D", {"morning": time(8, 0)}, start=DAY,
                          days=["sunday"], frequency=Frequency.weekly)
    as_needed = add_medicine(db_session, w.parent, "Paracetamol", {}, start=DAY,
                             frequency=Frequency.as_needed)

    assert stock.daily_use(twice_daily(db_session, w)) == 2  # 1 tablet assumed per dose
    assert stock.daily_use(twice_daily(db_session, w, Decimal("0.5"))) == 1
    assert stock.daily_use(weekly) == Decimal(1) / 7
    assert stock.daily_use(as_needed) is None


def test_a_weekly_medicine_does_not_lose_a_day_to_rounding():
    # 1/7 a day can't be stored exactly, so 4 / (1/7) is 27.999...; it must count as 28.
    per_day = Decimal(1) * (Decimal(1) / 7)
    assert stock.days_left(Decimal(4), per_day) == 28
    assert stock.days_left(Decimal(1), per_day) == 7
    assert stock.days_left(Decimal("3.5"), Decimal(1)) == 3  # a real half day still rounds down


def test_an_untracked_medicine_is_left_alone(db_session):
    w = make_world(db_session)
    medicine = twice_daily(db_session, w)

    take(db_session, w, medicine, 8)

    assert stock.balance(db_session, medicine.id) is None
    assert db_session.query(StockEntry).count() == 0


def test_refill_then_taken_doses_subtract_once_each(db_session):
    w = make_world(db_session)
    medicine = twice_daily(db_session, w)
    stock.record_refill(db_session, medicine, Decimal(20), w.user, local(DAY, 7, 0))

    dose = take(db_session, w, medicine, 8)
    doses.mark_taken(db_session, [dose], local(DAY, 8, 30), via="web_caregiver")  # again

    assert stock.balance(db_session, medicine.id) == 19
    summary = stock.summary(db_session, medicine, DAY)
    assert (summary.units_left, summary.units_used, summary.days_left) == (19, 1, 9)
    assert summary.runs_out_on == DAY + timedelta(days=9)
    assert summary.units_per_dose_assumed is True


def test_a_count_sets_the_total_and_starts_tracking(db_session):
    w = make_world(db_session)
    medicine = twice_daily(db_session, w)

    stock.record_count(db_session, medicine, Decimal(14), w.user, NOW)
    assert stock.balance(db_session, medicine.id) == 14
    stock.record_count(db_session, medicine, Decimal(9), w.user, NOW + timedelta(hours=1))
    assert stock.balance(db_session, medicine.id) == 9


def test_low_stock_alert_is_raised_once_and_a_refill_closes_it(db_session):
    w = make_world(db_session)
    medicine = twice_daily(db_session, w)
    stock.record_refill(db_session, medicine, Decimal(8), w.user, local(DAY, 7, 0))  # 4 days

    take(db_session, w, medicine, 8)  # 7 left: 3 days, at the threshold
    take(db_session, w, medicine, 21)  # 6 left: still low, no second alert

    [alert] = db_session.query(Alert).filter_by(kind=AlertKind.low_stock).all()
    assert alert.details["days_left"] == 3 and alert.details["units_left"] == 7
    recipients = {m.member_id for m in db_session.query(OutboundMessage)
                  .filter_by(template="low_stock_alert")}
    assert recipients == {w.owner.id, w.caregiver.id}  # never the parent

    stock.record_refill(db_session, medicine, Decimal(30), w.user, local(DAY, 22, 0))
    assert alert.status == AlertStatus.acknowledged and alert.resolution == "refilled"


def test_low_stock_reaches_the_whole_family_in_the_apps_chat(db_session, chat_mode):
    w = make_world(db_session, linked=False)  # nobody has Telegram
    medicine = twice_daily(db_session, w)

    stock.record_count(db_session, medicine, Decimal(4), w.user, NOW)  # 2 days: low

    assert {m.member_id for m in db_session.query(OutboundMessage)
            .filter_by(template="low_stock_alert")} == {w.owner.id, w.caregiver.id}


def test_a_small_refill_does_not_close_the_low_stock_alert(db_session):
    w = make_world(db_session)
    medicine = twice_daily(db_session, w)
    stock.record_count(db_session, medicine, Decimal(4), w.user, NOW)  # 2 days: low

    stock.record_refill(db_session, medicine, Decimal(2), w.user, NOW + timedelta(hours=1))

    [alert] = db_session.query(Alert).filter_by(kind=AlertKind.low_stock).all()
    assert alert.status == AlertStatus.open


def test_used_counts_only_since_the_last_refill(db_session):
    w = make_world(db_session)
    medicine = twice_daily(db_session, w)
    stock.record_refill(db_session, medicine, Decimal(10), w.user, local(DAY, 7, 0))
    take(db_session, w, medicine, 8)
    stock.record_refill(db_session, medicine, Decimal(10), w.user, local(DAY, 12, 0))
    take(db_session, w, medicine, 21)

    summary = stock.summary(db_session, medicine, DAY)

    assert (summary.units_left, summary.units_used) == (18, 1)


# --- API -----------------------------------------------------------------------------------

def test_caregiver_records_a_refill_and_everyone_in_the_family_sees_stock(client, db_session):
    w = make_world(db_session)
    medicine = twice_daily(db_session, w)
    client.get("/api/v1/me", headers=as_user(CAREGIVER_PHONE))
    client.get("/api/v1/me", headers=as_user(PARENT_PHONE))

    refill = client.post(f"/api/v1/medicines/{medicine.id}/refills", json={"units": 30},
                         headers=as_user(CAREGIVER_PHONE))

    assert refill.status_code == 201
    assert refill.json()["units_left"] == 30 and refill.json()["days_left"] == 15
    for phone in (OWNER_PHONE, PARENT_PHONE):
        [item] = client.get(f"/api/v1/parents/{w.parent.id}/stock", headers=as_user(phone)).json()
        assert item["tracked"] is True and item["units_left"] == 30


def test_the_parent_and_strangers_cannot_change_stock(client, db_session):
    w = make_world(db_session)
    medicine = twice_daily(db_session, w)
    login(db_session, w.parent)

    for phone in (PARENT_PHONE, "+919800000099"):
        response = client.post(f"/api/v1/medicines/{medicine.id}/refills", json={"units": 5},
                               headers=as_user(phone))
        assert response.status_code == 404


def test_counts_are_checked(client, db_session):
    w = make_world(db_session)
    medicine = twice_daily(db_session, w)
    owner = as_user(OWNER_PHONE)

    assert client.post(f"/api/v1/medicines/{medicine.id}/stock-count", json={"units": -1},
                       headers=owner).status_code == 422
    assert client.post(f"/api/v1/medicines/{medicine.id}/refills", json={"units": 0},
                       headers=owner).status_code == 422
    counted = client.post(f"/api/v1/medicines/{medicine.id}/stock-count", json={"units": 6},
                          headers=owner)
    assert counted.json()["units_left"] == 6 and counted.json()["days_left"] == 3


def test_an_inactive_medicine_takes_no_refills(client, db_session):
    w = make_world(db_session)
    medicine = twice_daily(db_session, w)
    medicine.active = False
    db_session.commit()

    response = client.post(f"/api/v1/medicines/{medicine.id}/refills", json={"units": 5},
                           headers=as_user(OWNER_PHONE))

    assert response.status_code == 409


def test_taking_a_dose_on_the_dashboard_subtracts_stock(client, db_session):
    w = make_world(db_session)
    medicine = twice_daily(db_session, w)
    stock.record_refill(db_session, medicine, Decimal(10), w.user, local(DAY, 7, 0))
    dose = make_dose(db_session, w.parent, medicine, local(DAY, 8), status=DoseStatus.unconfirmed)

    client.post(f"/api/v1/dose-events/{dose.id}/confirm", headers=as_user(OWNER_PHONE))

    assert stock.balance(db_session, medicine.id) == 9
