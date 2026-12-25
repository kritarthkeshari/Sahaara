"""An action that arrives twice is done once (app/api/idempotency.py), on the real routes."""

import uuid
from datetime import date, time

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.api.idempotency import id_for, once
from app.models import (
    Family,
    FamilyMember,
    HistoryEntry,
    LabReport,
    MemberRole,
    Parent,
    Prescription,
    StockEntry,
    User,
)
from app.services import lab_flow, prescription_flow
from tests.conftest import as_user
from tests.factories import CAREGIVER_PHONE, OWNER_PHONE, add_medicine, login, make_world

EARNER = as_user(OWNER_PHONE)
JPEG = b"\xff\xd8\xff\xe0fake-jpeg-bytes"


def with_key(key: str, headers=EARNER) -> dict:
    return {**headers, "Idempotency-Key": key}


def count(db, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


@pytest.fixture
def world(db_session):
    return make_world(db_session)


@pytest.fixture
def medicine(db_session, world):
    return add_medicine(db_session, world.parent, "Amlodipine", {"morning": time(8, 0)},
                        start=date(2026, 12, 1))


def refill(client, medicine, headers, units=10):
    response = client.post(f"/api/v1/medicines/{medicine.id}/refills", json={"units": units},
                           headers=headers)
    assert response.status_code == 201
    return response.json()["units_left"]


# --- Refills: the case that would go wrong most often --------------------------------------

def test_a_refill_sent_twice_counts_once(client, medicine):
    assert refill(client, medicine, with_key("a")) == 10
    assert refill(client, medicine, with_key("a")) == 10  # the same answer again


def test_two_refills_of_the_same_size_both_count(client, medicine):
    assert refill(client, medicine, with_key("a")) == 10
    assert refill(client, medicine, with_key("b")) == 20


def test_without_a_key_every_request_is_an_action_of_its_own(client, medicine):
    assert refill(client, medicine, EARNER) == 10
    assert refill(client, medicine, EARNER) == 20


def test_a_key_belongs_to_one_person_and_one_medicine(client, db_session, world, medicine):
    login(db_session, world.caregiver)
    other = add_medicine(db_session, world.parent, "Metformin", {"night": time(21, 0)},
                         start=date(2026, 12, 1))
    refill(client, medicine, with_key("a"))

    assert refill(client, other, with_key("a")) == 10
    assert refill(client, medicine, with_key("a", as_user(CAREGIVER_PHONE))) == 20


def test_a_refused_action_can_be_sent_again(client, medicine):
    path = f"/api/v1/medicines/{medicine.id}/refills"
    assert client.post(path, json={"units": -1}, headers=with_key("a")).status_code == 422

    assert refill(client, medicine, with_key("a")) == 10


def test_a_key_that_is_far_too_long_is_refused(client, medicine):
    response = client.post(f"/api/v1/medicines/{medicine.id}/refills", json={"units": 10},
                           headers=with_key("k" * 65))
    assert response.status_code == 422


# --- Everything else that creates something -------------------------------------------------

@pytest.mark.parametrize("path, body, model", [
    ("/families", {"name": "Second family", "owner_name": "Earner"}, Family),
    ("/families/{family}/parents", {"name": "Mother", "phone": "+919800000055"}, Parent),
    ("/families/{family}/caregivers", {"name": "Neighbour", "phone": "+919800000066"},
     FamilyMember),
    ("/parents/{parent}/history", {"kind": "condition", "title": "Asthma"}, HistoryEntry),
])
def test_sent_twice_it_exists_once(client, db_session, world, path, body, model):
    url = "/api/v1" + path.format(family=world.family.id, parent=world.parent.id)
    before = count(db_session, model)

    first = client.post(url, json=body, headers=with_key("a"))
    again = client.post(url, json=body, headers=with_key("a"))

    assert (first.status_code, again.status_code) == (201, 201)
    assert first.json() == again.json()
    assert count(db_session, model) == before + 1


def test_a_family_sent_twice_has_one_owner(client, db_session, world):
    body = {"name": "Second family", "owner_name": "Earner"}
    family_id = client.post("/api/v1/families", json=body, headers=with_key("a")).json()["id"]
    client.post("/api/v1/families", json=body, headers=with_key("a"))

    owners = db_session.scalars(select(FamilyMember.role).where(
        FamilyMember.family_id == uuid.UUID(family_id))).all()
    assert owners == [MemberRole.owner]


@pytest.mark.parametrize("path, model, flow", [
    ("prescriptions", Prescription, prescription_flow),
    ("lab-reports", LabReport, lab_flow)])
def test_a_photo_sent_twice_is_saved_and_read_once(client, db_session, world, monkeypatch,
                                                   path, model, flow):
    read = []
    monkeypatch.setattr(flow, "run_extraction", read.append)

    def upload(key):
        return client.post(f"/api/v1/parents/{world.parent.id}/{path}", headers=with_key(key),
                           files={"file": ("photo.jpg", JPEG, "image/jpeg")})

    first, again = upload("a"), upload("a")

    assert (first.status_code, again.status_code) == (202, 202)
    assert first.json()["id"] == again.json()["id"]
    assert count(db_session, model) == 1
    assert read == [uuid.UUID(first.json()["id"])]  # reading costs money

    assert upload("b").json()["id"] != first.json()["id"]  # another photo


# --- The helper itself ----------------------------------------------------------------------

def test_the_id_is_the_same_only_for_the_same_person_action_and_key():
    ravi, asha = User(id=uuid.uuid4()), User(id=uuid.uuid4())

    assert id_for(ravi, "refill of 1", "k") == id_for(ravi, "refill of 1", "k")
    assert len({id_for(ravi, "refill of 1", "k"), id_for(asha, "refill of 1", "k"),
                id_for(ravi, "refill of 2", "k"), id_for(ravi, "refill of 1", "other"),
                id_for(ravi, "refill of 1", None), id_for(ravi, "refill of 1", None)}) == 6


def test_an_error_that_is_not_a_repeat_is_not_hidden(db_session, world):
    def broken():
        db_session.add(StockEntry(medicine_id=uuid.uuid4(), change=1, reason="refill"))
        db_session.commit()  # there's no such medicine

    with pytest.raises(IntegrityError):
        once(db_session, StockEntry, uuid.uuid4(), broken)
