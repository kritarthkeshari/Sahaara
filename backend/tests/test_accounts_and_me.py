"""Logins and roles (S10): invites by phone, /me, caregivers, and what a parent can reach."""

from datetime import date, time

from app.models import ConsentStatus, Parent, User
from app.services import accounts
from tests.conftest import as_user
from tests.factories import (
    CAREGIVER_PHONE,
    OWNER_PHONE,
    PARENT_PHONE,
    add_medicine,
    login,
    make_world,
)

OWNER = as_user(OWNER_PHONE)
CAREGIVER = as_user(CAREGIVER_PHONE)
PARENT = as_user(PARENT_PHONE)
STRANGER = as_user("+919800000099")


def test_logging_in_with_an_invited_phone_links_the_waiting_rows(db_session):
    w = make_world(db_session)
    user = User(auth_uid=f"dev:{CAREGIVER_PHONE}", phone=CAREGIVER_PHONE)
    db_session.add(user)
    db_session.commit()

    assert accounts.claim_invites(db_session, user) == 1
    db_session.refresh(w.caregiver)  # the update ran in SQL; reload the row
    assert w.caregiver.user_id == user.id
    assert accounts.claim_invites(db_session, user) == 0  # nothing new the second time


def test_a_row_already_linked_to_another_login_is_never_taken_over(db_session):
    w = make_world(db_session)
    first = login(db_session, w.parent)
    second = User(auth_uid="dev:another-login", phone=PARENT_PHONE)
    db_session.add(second)
    db_session.commit()

    assert accounts.claim_invites(db_session, second) == 0
    assert w.parent.user_id == first.id


def test_me_lists_the_role_of_each_login(client, db_session):
    w = make_world(db_session)

    def roles(headers):
        return client.get("/api/v1/me", headers=headers).json()["roles"]

    assert [r["role"] for r in roles(OWNER)] == ["earner"]
    assert [r["role"] for r in roles(CAREGIVER)] == ["caregiver"]
    assert roles(PARENT) == [{"role": "parent", "family_id": str(w.family.id),
                              "family_name": "Test family", "parent_id": str(w.parent.id),
                              "parent_name": "Test parent"}]
    assert roles(STRANGER) == []


def test_dev_login_ignores_spaces_and_dashes_in_the_phone(client, db_session):
    make_world(db_session)

    roles = client.get("/api/v1/me", headers=as_user("+91 98000-00001")).json()["roles"]

    assert [r["role"] for r in roles] == ["earner"]


def test_the_earner_invites_a_caregiver_who_then_sees_the_family(client, db_session):
    w = make_world(db_session)

    created = client.post(f"/api/v1/families/{w.family.id}/caregivers",
                          json={"name": "Neighbour", "phone": "+91 98000 00007"}, headers=OWNER)

    assert created.status_code == 201
    assert (created.json()["role"], created.json()["has_login"]) == ("caregiver", False)
    newcomer = as_user("+919800000007")
    roles = client.get("/api/v1/me", headers=newcomer).json()["roles"]
    assert [(r["role"], r["family_id"]) for r in roles] == [("caregiver", str(w.family.id))]
    assert client.get("/api/v1/families", headers=newcomer).json()[0]["role"] == "caregiver"


def test_only_the_earner_invites_and_a_phone_joins_a_family_once(client, db_session):
    w = make_world(db_session)
    client.get("/api/v1/me", headers=CAREGIVER)  # the caregiver logs in
    path = f"/api/v1/families/{w.family.id}/caregivers"
    body = {"name": "Someone", "phone": "+919800000008"}

    assert client.post(path, json=body, headers=CAREGIVER).status_code == 403
    assert client.post(path, json=body, headers=STRANGER).status_code == 404
    again = client.post(path, json={"name": "Again", "phone": CAREGIVER_PHONE}, headers=OWNER)
    assert again.status_code == 409


def test_members_list_shows_who_has_a_login_and_telegram(client, db_session):
    w = make_world(db_session)

    members = client.get(f"/api/v1/families/{w.family.id}/members", headers=OWNER).json()

    assert [(m["role"], m["has_login"], m["telegram_connected"]) for m in members] == [
        ("owner", True, True), ("caregiver", False, True)]
    assert client.get(f"/api/v1/families/{w.family.id}/members",
                      headers=STRANGER).status_code == 404


def test_a_parent_sees_their_own_doses_but_nothing_else_of_the_family(client, db_session):
    w = make_world(db_session)
    add_medicine(db_session, w.parent, "Amlodipine", {"morning": time(8, 0)},
                 start=date(2026, 12, 1))
    client.get("/api/v1/me", headers=PARENT)  # links the parent's login
    parent_path = f"/api/v1/parents/{w.parent.id}"

    for path in ("dose-events", "medicines", "stock", "adherence"):
        assert client.get(f"{parent_path}/{path}", headers=PARENT).status_code == 200, path
    # The family's alerts, members, prescriptions and message log aren't theirs.
    assert client.get(f"/api/v1/families/{w.family.id}/alerts", headers=PARENT).status_code == 404
    assert client.get(f"/api/v1/families/{w.family.id}/members",
                      headers=PARENT).status_code == 404
    assert client.get(f"{parent_path}/prescriptions", headers=PARENT).status_code == 404
    assert client.get(f"{parent_path}/messages", headers=PARENT).status_code == 404
    assert client.get("/api/v1/families", headers=PARENT).json() == []


def test_a_parent_reads_their_own_profile_and_members_read_it_too(client, db_session):
    w = make_world(db_session, consent=ConsentStatus.pending)
    client.get("/api/v1/me", headers=PARENT)  # links the parent's login
    path = f"/api/v1/parents/{w.parent.id}"

    own = client.get(path, headers=PARENT)
    assert own.status_code == 200
    assert own.json()["consent_status"] == "pending"
    assert own.json()["language"] == "hi"
    assert client.get(path, headers=OWNER).status_code == 200
    client.get("/api/v1/me", headers=CAREGIVER)
    assert client.get(path, headers=CAREGIVER).status_code == 200
    assert client.get(path, headers=STRANGER).status_code == 404


def test_a_parent_cannot_reach_another_parent(client, db_session):
    w = make_world(db_session)
    other = Parent(family_id=w.family.id, name="Other parent", phone="+919800000006")
    db_session.add(other)
    db_session.commit()
    client.get("/api/v1/me", headers=PARENT)

    assert client.get(f"/api/v1/parents/{other.id}/dose-events",
                      headers=PARENT).status_code == 404
    assert client.get(f"/api/v1/parents/{other.id}", headers=PARENT).status_code == 404


def test_me_says_whether_telegram_is_on(client, db_session, request):
    make_world(db_session)
    assert client.get("/api/v1/me", headers=OWNER).json()["telegram"] is True

    request.getfixturevalue("chat_mode")
    assert client.get("/api/v1/me", headers=OWNER).json()["telegram"] is False


def test_saying_yes_in_the_app_is_confirmed_in_the_chat(client, db_session, chat_mode):
    w = make_world(db_session, consent=ConsentStatus.pending, linked=False)
    login(db_session, w.parent)

    client.post(f"/api/v1/parents/{w.parent.id}/consent", json={"granted": True}, headers=PARENT)

    [line] = client.get("/api/v1/chat/messages", headers=PARENT,
                        params={"role": "parent", "family_id": str(w.family.id)}).json()
    assert "STOP" in line["text"]  # it also says how to turn them off


def test_only_the_parent_gives_or_withdraws_consent_in_the_app(client, db_session):
    w = make_world(db_session, consent=ConsentStatus.pending)
    client.get("/api/v1/me", headers=PARENT)
    path = f"/api/v1/parents/{w.parent.id}/consent"

    assert client.post(path, json={"granted": True}, headers=OWNER).status_code == 403
    assert client.post(path, json={"granted": True}, headers=STRANGER).status_code == 404
    granted = client.post(path, json={"granted": True}, headers=PARENT)
    assert granted.json()["consent_status"] == "granted"
    refused = client.post(path, json={"granted": False}, headers=PARENT)
    assert refused.json()["consent_status"] == "refused"
