"""Two people, or a person and the worker, act on the same thing at the same moment.

Each test uses two real database connections (`real_commits` in conftest.py), because that
is the only way two transactions can get in each other's way.
"""

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from datetime import time as clock
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.main import app
from app.models import (
    Alert,
    AlertKind,
    AlertStatus,
    DoseEvent,
    DoseStatus,
    Medicine,
    MedicineSchedule,
    MessageKind,
    OutboundMessage,
    Parent,
    Prescription,
    PrescriptionStatus,
    StockEntry,
    User,
)
from app.schemas import ApprovedMedicine
from app.services import doses, outbox, prescription_flow, reminders, sos, stock
from app.services.messaging import DryRunGateway
from tests.conftest import as_user
from tests.factories import OWNER_PHONE, add_medicine, local, make_dose, make_world

DAY = date(2026, 12, 17)
AT_8 = local(DAY, 8, 0)


def together(*actions) -> list:
    """Run each action in a thread of its own, all starting at once. Returns what each one
    returned, or the error it raised."""
    ready = threading.Barrier(len(actions))

    def run(action):
        ready.wait()
        try:
            return action()
        except Exception as error:  # noqa: BLE001 - the test looks at it
            return error

    with ThreadPoolExecutor(len(actions)) as threads:
        return list(threads.map(run, actions))


def world_with_a_reminded_dose(db):
    w = make_world(db)
    medicine = add_medicine(db, w.parent, "Amlodipine", {"morning": clock(8, 0)}, start=DAY)
    dose = make_dose(db, w.parent, medicine, AT_8, DoseStatus.reminded)
    dose.reminded_at = AT_8
    dose.followed_up_at = AT_8 + timedelta(hours=1)
    stock.record_refill(db, medicine, 10, w.user, AT_8)
    db.commit()
    return w, dose


def test_a_dose_confirmed_while_the_worker_checks_is_not_marked_missed(real_commits):
    with real_commits() as parents_phone, real_commits() as worker:
        _, dose = world_with_a_reminded_dose(parents_phone)
        expired = AT_8 + timedelta(hours=2)

        # The parent's "I took it" has been written but not yet saved for good...
        held = parents_phone.scalar(select(DoseEvent).where(DoseEvent.id == dose.id)
                                    .with_for_update())
        held.status = DoseStatus.taken
        parents_phone.flush()
        # ...at the moment the worker looks for doses nobody answered.
        assert reminders.mark_unconfirmed(worker, expired) == 0
        parents_phone.commit()

        assert reminders.mark_unconfirmed(worker, expired) == 0
        assert worker.get(DoseEvent, dose.id, populate_existing=True).status == DoseStatus.taken
        assert worker.scalar(select(func.count(Alert.id))) == 0  # no false alarm


def test_confirming_waits_for_the_worker_and_then_counts(real_commits):
    with real_commits() as setup:
        _, dose = world_with_a_reminded_dose(setup)

    def worker():
        with real_commits() as db:
            held = db.scalar(select(DoseEvent).where(DoseEvent.id == dose.id).with_for_update())
            held.status = DoseStatus.unconfirmed
            db.flush()
            time.sleep(0.3)  # not saved yet
            db.commit()

    def parent():
        time.sleep(0.1)  # the worker is in the middle of it
        with real_commits() as db:
            return len(doses.mark_taken(db, [db.get(DoseEvent, dose.id)], AT_8, "web_parent"))

    assert together(worker, parent) == [None, 1]
    with real_commits() as db:
        assert db.get(DoseEvent, dose.id).status == DoseStatus.taken


def test_two_people_confirm_the_same_dose(real_commits, monkeypatch):
    with real_commits() as setup:
        w, dose = world_with_a_reminded_dose(setup)
    # Both have looked at the dose before either has saved: the worst case.
    real_check = doses.can_confirm
    monkeypatch.setattr(doses, "can_confirm",
                        lambda *args: (real_check(*args), time.sleep(0.2))[0])

    def confirm(via):
        with real_commits() as db:
            return len(doses.mark_taken(db, [db.get(DoseEvent, dose.id)], AT_8, via))

    results = together(lambda: confirm("web_parent"), lambda: confirm("web_caregiver"))

    assert sorted(results) == [0, 1]  # the first one counts, and nobody sees an error
    with real_commits() as db:
        assert db.scalar(select(func.sum(StockEntry.change))) == 9  # one tablet, not two


def test_help_pressed_twice_is_one_alarm(real_commits):
    with real_commits() as setup:
        w = make_world(setup)

    def press():
        with real_commits() as db:
            return sos.raise_sos(db, DryRunGateway(), AT_8, db.get(Parent, w.parent.id),
                                 "help", "web_button").id

    first, second = together(press, press)

    assert first == second
    with real_commits() as db:
        assert db.scalar(select(func.count(Alert.id))) == 1
        told = db.scalars(select(OutboundMessage.member_id)
                          .where(OutboundMessage.template == "sos_alert")).all()
        assert sorted(told) == sorted([w.owner.id, w.caregiver.id])  # each once


def test_a_press_while_someone_answers_the_alarm_is_a_new_one(real_commits):
    # Without waiting for the answer, it would be added to an alarm that has just ended, and
    # nobody would hear it.
    with real_commits() as setup:
        w = make_world(setup)
        first = sos.raise_sos(setup, DryRunGateway(), AT_8, w.parent, "help", "web_button")

    def answer():
        with real_commits() as db:
            held = db.scalar(select(Alert).where(Alert.id == first.id).with_for_update())
            held.status = AlertStatus.acknowledged
            db.flush()
            time.sleep(0.3)  # not saved yet
            db.commit()

    def press():
        time.sleep(0.1)
        with real_commits() as db:
            return sos.raise_sos(db, DryRunGateway(), AT_8 + timedelta(minutes=5),
                                 db.get(Parent, w.parent.id), "help", "web_button")

    _, second = together(answer, press)

    assert second.id != first.id and second.status == AlertStatus.open


def test_the_api_and_the_worker_never_send_the_same_message(real_commits):
    with real_commits() as setup:
        w = make_world(setup)
        setup.add(OutboundMessage(member_id=w.owner.id, kind=MessageKind.alert,
                                  template="member_linked", params={}))
        setup.commit()

    class SlowGateway(DryRunGateway):
        def send_template(self, *args, **kwargs):
            time.sleep(0.2)
            return super().send_template(*args, **kwargs)

    gateway = SlowGateway()

    def send():
        with real_commits() as db:
            return outbox.send_queued(db, gateway, AT_8)["sent"]

    assert sorted(together(send, send)) == [0, 1]
    assert len(gateway.sent) == 1


def test_two_people_answer_the_same_sos(real_commits):
    with real_commits() as setup:
        w = make_world(setup)
        alert = sos.raise_sos(setup, DryRunGateway(), AT_8, w.parent, "help", "web_button")

    def answer(member, resolution):
        with real_commits() as db:
            mine = db.get(Alert, alert.id)
            time.sleep(0.2)  # both have it on the screen as open
            return sos.acknowledge(db, DryRunGateway(), AT_8, mine, db.merge(member), None,
                                   resolution)

    results = together(lambda: answer(w.owner, "on_it"),
                       lambda: answer(w.caregiver, "false_alarm"))

    assert sorted(results) == [False, True]
    with real_commits() as db:
        saved = db.scalar(select(Alert).where(Alert.kind == AlertKind.sos))
        first = w.owner if results[0] else w.caregiver
        assert saved.acknowledged_member_id == first.id
        assert saved.resolution == ("on_it" if results[0] else "false_alarm")


def test_approving_twice_creates_the_medicines_once(real_commits, monkeypatch):
    with real_commits() as setup:
        w = make_world(setup)
        prescription = Prescription(parent_id=w.parent.id, uploaded_by=w.user.id, file_key="x",
                                    mime_type="image/jpeg", status=PrescriptionStatus.needs_review)
        setup.add(prescription)
        setup.commit()
    chosen = [ApprovedMedicine(name="Amlodipine", strength="5 mg", frequency="daily",
                               timings=["morning"])]
    # Both have got past the first checks before either has saved.
    monkeypatch.setattr(prescription_flow.check, "allergy_warnings",
                        lambda *args: time.sleep(0.2) or [])

    def approve():
        with real_commits() as db:
            created = prescription_flow.approve(
                db, db.get(Prescription, prescription.id), db.get(Parent, w.parent.id),
                db.get(User, w.user.id), chosen, start=DAY)
            return [m.id for m in created]

    first, second = together(approve, approve)

    assert first == second and len(first) == 1  # both see the same medicine
    with real_commits() as db:
        assert db.scalar(select(func.count(Medicine.id))) == 1
        assert db.scalar(select(func.count(MedicineSchedule.id))) == 1


def test_the_same_refill_twice_counts_once(real_commits, monkeypatch):
    with real_commits() as setup:
        w, dose = world_with_a_reminded_dose(setup)
    real_refill = stock.record_refill
    monkeypatch.setattr(stock, "record_refill",
                        lambda *args: time.sleep(0.2) or real_refill(*args))
    client = TestClient(app)

    def press():
        return client.post(f"/api/v1/medicines/{dose.medicine_id}/refills", json={"units": 10},
                           headers={**as_user(OWNER_PHONE), "Idempotency-Key": "a"})

    first, second = together(press, press)

    assert (first.status_code, second.status_code) == (201, 201)
    with real_commits() as db:
        assert db.scalar(select(func.sum(StockEntry.change))) == 20  # 10 at the start, plus 10


def test_two_counts_do_not_add_up(real_commits, monkeypatch):
    # Both found 20 tablets where the app says 10. Adding the missing 10 twice would make 30.
    with real_commits() as setup:
        w, dose = world_with_a_reminded_dose(setup)
    real_balance = stock.balance
    monkeypatch.setattr(stock, "balance",
                        lambda *args: (real_balance(*args), time.sleep(0.1))[0])

    def set_count():
        with real_commits() as db:
            stock.record_count(db, db.get(Medicine, dose.medicine_id), Decimal(20),
                               db.get(User, w.user.id), AT_8)

    assert together(set_count, set_count) == [None, None]
    with real_commits() as db:
        assert db.scalar(select(func.sum(StockEntry.change))) == 20


def test_a_new_logins_first_two_requests(real_commits):
    client = TestClient(app)

    def open_page():
        return client.get("/api/v1/me", headers=as_user("+919800000099")).status_code

    assert together(open_page, open_page) == [200, 200]
    with real_commits() as db:
        assert db.scalar(select(func.count(User.id))) == 1
