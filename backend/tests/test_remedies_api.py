"""The home remedies API (S18): who may read it, and which records it uses."""

from datetime import date, time

import pytest

from app.models import HistoryEntry, HistoryKind
from tests.conftest import as_user
from tests.factories import (
    CAREGIVER_PHONE,
    OWNER_PHONE,
    PARENT_PHONE,
    add_medicine,
    login,
    make_world,
)

EARNER = as_user(OWNER_PHONE)


@pytest.fixture
def world(db_session):
    world = make_world(db_session)
    login(db_session, world.caregiver)
    login(db_session, world.parent)
    return world


def record(db, world, kind, title, until=None):
    db.add(HistoryEntry(parent_id=world.parent.id, kind=HistoryKind(kind), title=title,
                        until=until, created_by=world.user.id))
    db.commit()


def get(client, world, headers=EARNER):
    return client.get(f"/api/v1/parents/{world.parent.id}/remedies", headers=headers)


def by_key(response):
    return {s["remedy"]["key"]: s for s in response.json()["suggestions"]}


def test_a_diagnosis_brings_remedies_checked_against_the_medicines(client, db_session, world):
    record(db_session, world, "condition", "Type 2 diabetes")
    add_medicine(db_session, world.parent, "Glimepiride", {"morning": time(8)}, date(2026, 12, 1))

    response = get(client, world)

    assert response.status_code == 200
    karela = by_key(response)["karela"]
    assert (karela["status"], karela["helps"]) == ("ask", ["Type 2 diabetes"])
    note = karela["notes"][0]
    assert note["because"] == "Glimepiride"
    assert note["source"]["url"].startswith("https://www.mskcc.org/")
    assert response.json()["pages_read_on"] == "2026-12-22"


def test_only_what_is_true_now_counts(client, db_session, world):
    record(db_session, world, "condition", "High cholesterol")
    record(db_session, world, "condition", "Constipation", until="2020")  # over
    record(db_session, world, "past_medicine", "Warfarin")  # taken years ago
    record(db_session, world, "allergy", "Peanuts")
    record(db_session, world, "allergy", "Garlic", until="2019")  # outgrown
    stopped = add_medicine(db_session, world.parent, "Ecosprin", {"night": time(21)},
                           date(2026, 12, 1))
    stopped.active = False
    db_session.commit()

    found = by_key(get(client, world))

    assert "isabgol" not in found
    assert found["nuts"]["status"] == "avoid"
    assert found["garlic"]["status"] == "weak"  # no blood thinner now, no allergy now


def test_a_diagnosis_typed_twice_is_listed_once(client, db_session, world):
    record(db_session, world, "condition", "High BP")
    record(db_session, world, "condition", "High BP")
    assert by_key(get(client, world))["salt"]["helps"] == ["High BP"]


def test_an_empty_history_is_an_empty_list(client, world):
    body = get(client, world).json()
    assert body["suggestions"] == body["see_doctor"] == body["no_remedies_for"] == []


def test_the_earner_and_caregivers_read_it_and_nobody_else(client, world):
    assert get(client, world, as_user(CAREGIVER_PHONE)).status_code == 200
    # Not on the parent's own screen: the family decides what to pass on.
    assert get(client, world, as_user(PARENT_PHONE)).status_code == 404
    assert get(client, world, as_user("+919800000099")).status_code == 404
