"""The medical history API (S15): the earner writes, caregivers and the parent read."""

import logging
from datetime import date, time

import pytest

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
CAREGIVER = as_user(CAREGIVER_PHONE)
STRANGER = as_user("+919800000099")
DIABETES = {"kind": "condition", "title": "Type 2 diabetes", "since": "2015"}


@pytest.fixture
def world(db_session):
    world = make_world(db_session)
    login(db_session, world.caregiver)
    return world


@pytest.fixture
def medicine(db_session, world):
    return add_medicine(db_session, world.parent, "Metformin", {"night": time(21, 0)},
                        date(2026, 12, 1))


def url(world):
    return f"/api/v1/parents/{world.parent.id}/history"


def add(client, world, body, headers=EARNER):
    return client.post(url(world), headers=headers, json=body)


def test_a_new_parent_has_an_empty_history(client, world):
    body = client.get(url(world), headers=EARNER).json()

    assert body["entries"] == body["medicines"] == []
    assert set(body["profile"].values()) == {None}


def test_entries_are_listed_newest_first_and_unknown_dates_last(client, world):
    add(client, world, {"kind": "allergy", "title": "Penicillin"})
    add(client, world, DIABETES)
    add(client, world, {"kind": "surgery", "title": "Cataract operation", "since": "2021-03",
                        "until": "2021-03", "details": " Left eye "})

    entries = client.get(url(world), headers=EARNER).json()["entries"]

    assert [e["title"] for e in entries] == ["Cataract operation", "Type 2 diabetes",
                                             "Penicillin"]
    assert entries[0]["details"] == "Left eye"
    assert entries[1]["since"] == "2015"  # no month or day is invented


@pytest.mark.parametrize("change", [
    {"title": "   "}, {"kind": "other"}, {"since": "March 2015"}, {"since": "2999"},
    {"since": "2015", "until": "2014"},
])
def test_bad_entries_are_refused(client, world, change):
    assert add(client, world, {**DIABETES, **change}).status_code == 422


def test_an_entry_can_be_corrected_and_deleted(client, world):
    entry_id = add(client, world, DIABETES).json()["id"]

    changed = client.put(f"/api/v1/history/{entry_id}", headers=EARNER,
                         json={"title": "Type 2 diabetes", "since": "2014-08", "until": ""})
    assert (changed.json()["since"], changed.json()["until"]) == ("2014-08", None)

    assert client.delete(f"/api/v1/history/{entry_id}", headers=EARNER).status_code == 204
    assert client.get(url(world), headers=EARNER).json()["entries"] == []


def test_the_key_facts_are_saved_and_replaced(client, world):
    path = f"/api/v1/parents/{world.parent.id}/health-profile"
    facts = {"blood_group": "B+", "birth_year": 1955, "doctor_name": "Dr. Example",
             "doctor_phone": "0571-2400000", "hospital": "", "care_notes": "Hard of hearing"}
    assert client.put(path, headers=EARNER, json=facts).status_code == 200
    client.put(path, headers=EARNER, json={**facts, "care_notes": None})

    profile = client.get(url(world), headers=EARNER).json()["profile"]

    assert profile == {**facts, "hospital": None, "care_notes": None}


@pytest.mark.parametrize("facts", [
    {"blood_group": "C+"}, {"birth_year": 1800}, {"birth_year": 2999},
    {"doctor_phone": "call him"},
])
def test_impossible_facts_are_refused(client, world, facts):
    path = f"/api/v1/parents/{world.parent.id}/health-profile"
    assert client.put(path, headers=EARNER, json=facts).status_code == 422


def test_a_medicine_gets_its_reason_and_since_when(client, world, medicine):
    condition_id = add(client, world, DIABETES).json()["id"]
    path = f"/api/v1/medicines/{medicine.id}/background"

    saved = client.put(path, headers=EARNER,
                       json={"taking_since": "2015-06", "condition_id": condition_id})
    assert saved.status_code == 200

    listed = client.get(url(world), headers=EARNER).json()["medicines"][0]
    assert (listed["taking_since"], listed["condition_id"]) == ("2015-06", condition_id)
    assert listed["start_date"] == "2026-12-01"  # the reminders' start doesn't move

    # Deleting the condition keeps the medicine, without the link.
    client.delete(f"/api/v1/history/{condition_id}", headers=EARNER)
    listed = client.get(url(world), headers=EARNER).json()["medicines"][0]
    assert (listed["active"], listed["condition_id"]) == (True, None)


def test_a_medicine_can_only_be_for_a_condition_of_the_same_parent(client, world, medicine,
                                                                   db_session):
    allergy = add(client, world, {"kind": "allergy", "title": "Dust"}).json()["id"]
    other = client.post(f"/api/v1/families/{world.family.id}/parents", headers=EARNER,
                        json={"name": "Second parent", "phone": "+919800000008"}).json()["id"]
    theirs = client.post(f"/api/v1/parents/{other}/history", headers=EARNER,
                         json=DIABETES).json()["id"]

    for wrong in (allergy, theirs):
        response = client.put(f"/api/v1/medicines/{medicine.id}/background", headers=EARNER,
                              json={"condition_id": wrong})
        assert response.status_code == 422


def test_a_stopped_medicine_leaves_the_list_but_stays_in_the_history(client, world, medicine):
    path = f"/api/v1/medicines/{medicine.id}/stop"
    assert client.post(path, headers=EARNER).json()["active"] is False

    current = client.get(f"/api/v1/parents/{world.parent.id}/medicines", headers=EARNER)
    assert current.json() == []
    assert client.get(url(world), headers=EARNER).json()["medicines"][0]["active"] is False
    assert client.post(path, headers=EARNER).status_code == 409


def test_who_can_see_and_change_the_history(client, world, medicine, db_session):
    login(db_session, world.parent)
    entry_id = add(client, world, DIABETES).json()["id"]
    parent_url = f"/api/v1/parents/{world.parent.id}"
    writes = [("post", url(world), DIABETES),
              ("put", f"{parent_url}/health-profile", {}),
              ("put", f"/api/v1/history/{entry_id}", {"title": "x"}),
              ("delete", f"/api/v1/history/{entry_id}", None),
              ("put", f"/api/v1/medicines/{medicine.id}/background", {}),
              ("post", f"/api/v1/medicines/{medicine.id}/stop", None)]

    assert client.get(url(world), headers=CAREGIVER).status_code == 200
    own = client.get(url(world), headers=as_user(PARENT_PHONE))
    assert own.json()["entries"][0]["title"] == "Type 2 diabetes"
    assert client.get(url(world), headers=STRANGER).status_code == 404
    for method, path, body in writes:
        for headers, expected in ((CAREGIVER, 403), (as_user(PARENT_PHONE), 404),
                                  (STRANGER, 404)):
            response = client.request(method, path, headers=headers, json=body)
            assert response.status_code == expected, (method, path, expected)


def test_health_details_never_reach_the_logs(client, world, caplog):
    with caplog.at_level(logging.DEBUG, logger="app"):
        add(client, world, DIABETES)
        client.get(url(world), headers=EARNER)
    assert "diabetes" not in caplog.text.lower()


def test_a_parent_cant_read_another_parents_history(client, world, db_session):
    login(db_session, world.parent)
    other = client.post(f"/api/v1/families/{world.family.id}/parents", headers=EARNER,
                        json={"name": "Second parent", "phone": "+919800000008"}).json()["id"]
    response = client.get(f"/api/v1/parents/{other}/history", headers=as_user(PARENT_PHONE))
    assert response.status_code == 404
