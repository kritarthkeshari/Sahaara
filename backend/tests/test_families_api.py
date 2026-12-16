"""Families and parents API."""

from tests.conftest import as_user

EARNER = as_user("+919800000001")
STRANGER = as_user("+919800000099")


def create_family(client, headers=EARNER):
    response = client.post("/api/v1/families", json={"name": "Test family",
                                                     "owner_name": "Rahul"}, headers=headers)
    assert response.status_code == 201
    return response.json()


def add_parent(client, family_id, headers=EARNER, **extra):
    body = {"name": "Sunita", "phone": "+919800000002", **extra}
    return client.post(f"/api/v1/families/{family_id}/parents", json=body, headers=headers)


def test_creator_becomes_the_owner(client):
    family = create_family(client)

    assert family["role"] == "owner"
    assert family["parents"] == []


def test_families_are_listed_only_for_their_members(client):
    family = create_family(client)

    mine = client.get("/api/v1/families", headers=EARNER).json()
    theirs = client.get("/api/v1/families", headers=STRANGER).json()

    assert [f["id"] for f in mine] == [family["id"]]
    assert theirs == []


def test_owner_adds_a_parent_with_default_dose_times(client):
    family = create_family(client)

    response = add_parent(client, family["id"])

    assert response.status_code == 201
    parent = response.json()
    assert (parent["morning_time"], parent["afternoon_time"], parent["night_time"]) == (
        "08:00:00", "14:00:00", "21:00:00")
    assert parent["consent_status"] == "pending"  # nothing is sent until they say yes
    listed = client.get("/api/v1/families", headers=EARNER).json()[0]["parents"]
    assert [p["id"] for p in listed] == [parent["id"]]


def test_strangers_cannot_add_parents_to_a_family(client):
    family = create_family(client)

    assert add_parent(client, family["id"], headers=STRANGER).status_code == 404


def test_parent_phone_is_validated(client):
    family = create_family(client)

    assert add_parent(client, family["id"], phone="12345").status_code == 422
    assert add_parent(client, family["id"], phone="+91 98000 00003").status_code == 201
