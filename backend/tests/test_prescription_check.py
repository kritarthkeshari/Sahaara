"""The safety check's rules (app/services/prescription_check.py) and what they protect."""

from datetime import UTC, date, datetime, time
from decimal import Decimal

import pytest

from app.models import (
    ConsentStatus,
    DoseEvent,
    DoseStatus,
    HistoryEntry,
    HistoryKind,
    Medicine,
    Prescription,
    PrescriptionStatus,
    StockReason,
)
from app.schemas import ApprovedMedicine, CheckMedicine
from app.services import prescription_check as check
from app.services import prescription_flow as flow
from app.services import reminders, stock
from tests.factories import add_medicine, local, make_dose, make_world

TODAY = date(2026, 12, 22)


# --- Names --------------------------------------------------------------------

@pytest.mark.parametrize(("a", "b", "same", "overlap"), [
    ("Glimepiride", "Tab. Glimepiride 2mg", True, True),
    ("Amoxicillin", "AMOXYCILLIN cap", True, True),
    ("Telmisartan", "Telmisartan + Amlodipine", False, True),
    ("Metformin", "Metoprolol", False, False),
    ("Vitamin D3", "Vitamin B12", False, False),
    ("500 mg", "250 mg", False, False),  # no name at all never matches
])
def test_names_are_compared_by_the_words_that_matter(a, b, same, overlap):
    assert (check.same_name(a, b), check.overlaps(a, b)) == (same, overlap)


# --- What changed -------------------------------------------------------------

def new(name, strength="5 mg", units=1, frequency="daily", timings=("morning",)):
    return CheckMedicine(name=name, strength=strength, units_per_dose=units, frequency=frequency,
                         timings=list(timings))


def test_each_current_medicine_is_same_changed_or_missing(db_session):
    world = make_world(db_session)
    for name in ("Amlodipine", "Metformin", "Losartan"):
        medicine = add_medicine(db_session, world.parent, name, {"morning": time(8)}, TODAY)
        medicine.strength, medicine.units_per_dose = "5 mg", Decimal("1.00")
    db_session.commit()
    current = check.current_medicines(db_session, world.parent.id, TODAY)

    result = check.compare(current, [new("Amlodipine", "5mg"),
                                     new("Metformin", "10 mg", 2, timings=("night", "morning")),
                                     new("Aspirin")])

    assert [(c.medicine.name, c.status, c.matched) for c in result] == [
        ("Amlodipine", "same", "Amlodipine"), ("Metformin", "changed", "Metformin"),
        ("Losartan", "missing", None)]
    assert result[1].changes == ["strength: 5 mg → 10 mg", "dose: 1 → 2",
                                 "times: morning → morning, night"]


def test_stopped_and_finished_medicines_arent_current(db_session):
    world = make_world(db_session)
    add_medicine(db_session, world.parent, "Finished", {"morning": time(8)}, date(2026, 12, 1),
                 end=date(2026, 12, 21))
    stopped = add_medicine(db_session, world.parent, "Stopped", {"morning": time(8)}, TODAY)
    stopped.active = False
    add_medicine(db_session, world.parent, "Last day", {"morning": time(8)}, TODAY, end=TODAY)
    db_session.commit()

    names = [m.name for m in check.current_medicines(db_session, world.parent.id, TODAY)]
    assert names == ["Last day"]


# --- Allergies ----------------------------------------------------------------

@pytest.mark.parametrize(("allergy", "medicine"), [
    ("Penicillin", "Amoxicillin"), ("Penicillin allergy", "Tab Augmentin 625"),
    ("Penicillin", "Co-amoxiclav"), ("Amoxycillin", "Ampicillin"), ("Penicillin", "Cloxacillin"),
    ("Cephalexin", "Cefixime"), ("Sulfa drugs", "Co-trimoxazole"), ("Sulpha", "Septran"),
    ("Aspirin", "Ibuprofen"), ("Painkillers", "Aceclofenac"), ("Ibuprofen", "Ecosprin 75"),
    ("Metformin", "Metformin SR 500 mg"),  # no family: matched by its own name
])
def test_a_recorded_allergy_is_matched_by_name_or_family(allergy, medicine):
    assert check.allergy_reason(allergy, medicine)


@pytest.mark.parametrize(("allergy", "medicine"), [
    ("Penicillin", "Metformin"), ("Dust", "Aspirin"), ("Folic acid", "Mefenamic acid"),
    ("Sulfa drugs", "Glimepiride"), ("Painkillers", "Paracetamol"),
    ("Penicillin", "Cefixime"),  # families aren't compared: a known limitation, shown on screen
])
def test_other_medicines_get_no_warning(allergy, medicine):
    assert check.allergy_reason(allergy, medicine) is None


def test_only_allergies_that_havent_ended_count(db_session):
    world = make_world(db_session)
    for kind, title, until in ((HistoryKind.allergy, "Penicillin", None),
                               (HistoryKind.allergy, "Eggs", "2010"),
                               (HistoryKind.condition, "Asthma", None)):
        db_session.add(HistoryEntry(parent_id=world.parent.id, kind=kind, title=title,
                                    until=until, created_by=world.user.id))
    db_session.commit()
    assert check.recorded_allergies(db_session, world.parent.id) == ["Penicillin"]


# --- Approving with old medicines to stop ---------------------------------------

def approve(db, world, items, **options):
    prescription = Prescription(parent_id=world.parent.id, uploaded_by=world.user.id,
                                file_key="x", mime_type="image/jpeg",
                                status=PrescriptionStatus.needs_review)
    db.add(prescription)
    db.commit()
    medicines = [ApprovedMedicine(name=name, strength=strength, frequency="daily",
                                  timings=["morning", "night"]) for name, strength in items]
    return flow.approve(db, prescription, world.parent, world.user, medicines, **options)


@pytest.mark.parametrize(("strength", "stock_left"), [("5mg", 12), ("10 mg", None)])
def test_a_replacement_keeps_what_the_family_knows(db_session, strength, stock_left):
    world = make_world(db_session)
    old = add_medicine(db_session, world.parent, "Amlodipine", {"morning": time(8)}, TODAY)
    old.strength, old.taking_since = "5 mg", "2019"
    stock.add_entry(db_session, old, Decimal(12), StockReason.refill, datetime.now(UTC))
    db_session.commit()

    [created] = approve(db_session, world, [("Tab Amlodipine", strength)], stop_ids=[old.id])

    assert (old.active, created.active, created.taking_since) == (False, True, "2019")
    # Tablets of another strength aren't the same stock.
    assert stock.balance(db_session, created.id) == stock_left


def test_a_combination_doesnt_inherit_one_part(db_session):
    world = make_world(db_session)
    old = add_medicine(db_session, world.parent, "Telmisartan", {"morning": time(8)}, TODAY)
    old.taking_since = "2019"
    db_session.commit()
    [created] = approve(db_session, world, [("Telmisartan + Amlodipine", None)],
                        stop_ids=[old.id])
    assert (old.active, created.taking_since) == (False, None)


def test_a_dose_already_asked_isnt_asked_again_for_the_replacement(db_session):
    """Approved at 8:20, after the old medicine's 8:00 dose: no second morning dose."""
    world = make_world(db_session)
    world.parent.consent_status = ConsentStatus.granted
    old = add_medicine(db_session, world.parent, "Amlodipine", {"morning": time(8)},
                       date(2026, 12, 1))
    make_dose(db_session, world.parent, old, local(TODAY, 8), DoseStatus.taken)

    created = approve(db_session, world, [("Amlodipine", "10 mg"), ("Metformin", "500 mg")],
                      stop_ids=[old.id], start=TODAY)
    reminders.create_dose_events(db_session, datetime(2026, 12, 22, 2, 50, tzinfo=UTC))

    slots = {m.name: sorted(d.slot for d in db_session.query(DoseEvent)
                            .filter(DoseEvent.medicine_id == m.id)) for m in created}
    assert slots == {"Amlodipine": ["night"], "Metformin": ["morning", "night"]}


def test_nothing_is_saved_when_the_approval_is_refused(db_session):
    world = make_world(db_session)
    old = add_medicine(db_session, world.parent, "Amlodipine", {"morning": time(8)}, TODAY)
    db_session.add(HistoryEntry(parent_id=world.parent.id, kind=HistoryKind.allergy,
                                title="Penicillin", created_by=world.user.id))
    db_session.commit()

    with pytest.raises(flow.FlowError, match="Recorded allergy: Amoxicillin and Penicillin"):
        approve(db_session, world, [("Amoxicillin", None)], stop_ids=[old.id])

    assert old.active
    assert db_session.query(Medicine).count() == 1
