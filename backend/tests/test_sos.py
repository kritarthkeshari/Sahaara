"""The SOS alarm (S12): raise, repeat until acknowledged, acknowledge from the web or Telegram."""

from datetime import date, timedelta

import pytest

from app.config import get_settings
from app.models import Alert, AlertKind, AlertStatus, Family, OutboundMessage
from app.services import replies, sos
from app.services.messaging import ChatboxGateway, DryRunGateway
from tests.conftest import as_user
from tests.factories import (
    CAREGIVER_CHAT,
    CAREGIVER_PHONE,
    OWNER_CHAT,
    OWNER_PHONE,
    PARENT_PHONE,
    local,
    login,
    make_world,
)

DAY = date(2026, 12, 17)
NOW = local(DAY, 22, 0)
_update_ids = iter(range(50_000, 60_000))


@pytest.fixture
def gateway():
    return DryRunGateway()


def tap(chat: int, data: str) -> dict:
    return {"update_id": next(_update_ids),
            "callback_query": {"id": "cb", "data": data, "message": {"chat": {"id": chat}}}}


def messages(db, template: str) -> list[OutboundMessage]:
    return db.query(OutboundMessage).filter_by(template=template).all()


def first_send_to(db, alert, member) -> OutboundMessage:
    return db.query(OutboundMessage).filter_by(alert_id=alert.id, template="sos_alert",
                                               member_id=member.id).one()


def test_an_sos_goes_to_everyone_with_buttons_and_the_parent_gets_fixed_text(db_session, gateway):
    w = make_world(db_session)

    alert = sos.raise_sos(db_session, gateway, NOW, w.parent, "seene mein dard hai",
                          source="telegram")

    assert [(m["to"], m["template"]) for m in gateway.sent] == [
        (str(OWNER_CHAT), "sos_alert"), (str(CAREGIVER_CHAT), "sos_alert"),
        (str(w.parent.telegram_chat_id), "ack_help")]
    owner_message = first_send_to(db_session, alert, w.owner)
    assert gateway.sent[0]["buttons"] == [("I've seen it ✅", f"a:{owner_message.id}"),
                                          ("False alarm", f"f:{owner_message.id}")]
    assert "112" in gateway.sent[2]["text"]
    assert alert.details == {"text": "seene mein dard hai", "source": "telegram"}


def test_an_unacknowledged_sos_repeats_every_2_minutes_up_to_the_limit(db_session, gateway):
    w = make_world(db_session)
    sos.raise_sos(db_session, gateway, NOW, w.parent, "help", source="telegram")
    limit = get_settings().sos_max_repeats

    assert sos.repeat_open(db_session, NOW + timedelta(minutes=1)) == 0
    for n in range(1, limit + 1):
        assert sos.repeat_open(db_session, NOW + timedelta(minutes=2 * n)) == 1
    assert sos.repeat_open(db_session, NOW + timedelta(minutes=2 * limit + 2)) == 0

    repeats = messages(db_session, "sos_repeat")
    assert len(repeats) == 2 * limit  # owner and caregiver, each time
    assert {m.member_id for m in repeats} == {w.owner.id, w.caregiver.id}


def test_repeats_go_only_to_members_who_connected_telegram(db_session, gateway):
    w = make_world(db_session)
    w.caregiver.telegram_chat_id = None
    db_session.commit()
    sos.raise_sos(db_session, gateway, NOW, w.parent, "help", source="telegram")

    sos.repeat_open(db_session, NOW + timedelta(minutes=2))

    assert [m.member_id for m in messages(db_session, "sos_repeat")] == [w.owner.id]


def test_acknowledging_on_the_dashboard_stops_repeats_and_tells_the_others(client, db_session):
    w = make_world(db_session)
    alert = sos.raise_sos(db_session, DryRunGateway(), NOW, w.parent, "help", source="telegram")

    response = client.post(f"/api/v1/alerts/{alert.id}/acknowledge",
                           json={"resolution": "false_alarm"}, headers=as_user(OWNER_PHONE))

    assert response.json()["status"] == "acknowledged"
    assert response.json()["resolution"] == "false_alarm"
    db_session.refresh(alert)  # changed by the API's own session
    assert alert.acknowledged_member_id == w.owner.id
    assert [m.member_id for m in messages(db_session, "sos_acknowledged")] == [w.caregiver.id]
    [to_parent] = messages(db_session, "ack_sos_seen")
    assert to_parent.parent_id == w.parent.id and to_parent.params == {"who": "Earner"}
    assert sos.repeat_open(db_session, NOW + timedelta(minutes=10)) == 0


def test_acknowledging_without_a_body_means_on_it(client, db_session):
    w = make_world(db_session)
    alert = sos.raise_sos(db_session, DryRunGateway(), NOW, w.parent, "help", source="telegram")

    response = client.post(f"/api/v1/alerts/{alert.id}/acknowledge", headers=as_user(OWNER_PHONE))

    assert response.json()["resolution"] == "on_it"


def test_the_caregiver_taps_ive_seen_it_on_telegram(db_session, gateway):
    w = make_world(db_session)
    alert = sos.raise_sos(db_session, gateway, NOW, w.parent, "help", source="telegram")
    ref = first_send_to(db_session, alert, w.caregiver).id

    result = replies.handle_update(db_session, tap(CAREGIVER_CHAT, f"a:{ref}"), gateway, NOW)

    assert result == "sos_on_it"
    assert alert.status == AlertStatus.acknowledged
    assert alert.acknowledged_member_id == w.caregiver.id
    assert [m.member_id for m in messages(db_session, "sos_acknowledged")] == [w.owner.id]
    assert [m.member_id for m in messages(db_session, "sos_ack_confirm")] == [w.caregiver.id]
    # The earner taps "False alarm" a moment later: the first answer stands.
    owner_ref = first_send_to(db_session, alert, w.owner).id
    late = replies.handle_update(db_session, tap(OWNER_CHAT, f"f:{owner_ref}"), gateway, NOW)
    assert late == "already_acknowledged" and alert.resolution == "on_it"


def test_a_tap_on_another_familys_sos_does_nothing(db_session, gateway):
    w = make_world(db_session)
    alert = sos.raise_sos(db_session, gateway, NOW, w.parent, "help", source="telegram")
    ref = first_send_to(db_session, alert, w.owner).id
    alert.family_id = make_other_family(db_session)
    db_session.commit()

    result = replies.handle_update(db_session, tap(CAREGIVER_CHAT, f"a:{ref}"), gateway, NOW)

    assert result == "unknown_button"
    assert alert.status == AlertStatus.open


def make_other_family(db):
    family = Family(name="Other family")
    db.add(family)
    db.flush()
    return family.id


def test_the_alarm_lists_open_sos_with_who_to_call_and_who_it_reached(client, db_session):
    w = make_world(db_session)
    w.caregiver.telegram_chat_id = None  # never connected Telegram
    db_session.commit()
    login(db_session, w.caregiver)
    sos.raise_sos(db_session, DryRunGateway(), NOW, w.parent, "help", source="telegram")

    [alarm] = client.get("/api/v1/me/alarms", headers=as_user(OWNER_PHONE)).json()

    assert alarm["parent_name"] == "Test parent" and alarm["text"] == "help"
    assert [(c["role"], c["phone"]) for c in alarm["contacts"]] == [
        ("parent", PARENT_PHONE), ("caregiver", CAREGIVER_PHONE)]  # not the viewer
    assert [(d["member_name"], d["status"]) for d in alarm["deliveries"]] == [
        ("Earner", "opened"), ("Caregiver", "failed")]  # the earner's page just loaded it
    assert alarm["deliveries"][1]["error"] == "family member has not connected Telegram"
    caregiver_view = client.get("/api/v1/me/alarms", headers=as_user(CAREGIVER_PHONE)).json()
    assert [a["id"] for a in caregiver_view] == [alarm["id"]]


def test_in_the_app_the_alarm_says_who_has_opened_it_and_nothing_repeats(client, db_session,
                                                                         chat_mode):
    w = make_world(db_session, linked=False)
    login(db_session, w.caregiver)
    alert = sos.raise_sos(db_session, ChatboxGateway(), NOW, w.parent, "help", source="web_chat")

    def deliveries(phone):
        [alarm] = client.get("/api/v1/me/alarms", headers=as_user(phone)).json()
        return [(d["member_name"], d["status"], d["error"]) for d in alarm["deliveries"]]

    assert deliveries(OWNER_PHONE) == [("Earner", "opened", None), ("Caregiver", "waiting", None)]
    assert deliveries(CAREGIVER_PHONE) == [("Earner", "opened", None),
                                           ("Caregiver", "opened", None)]
    # The alarm on the page keeps ringing by itself, so no copies pile up in the chat.
    assert sos.repeat_open(db_session, NOW + timedelta(minutes=10)) == 0
    assert alert.notify_count == 0 and messages(db_session, "sos_repeat") == []


def test_an_acknowledged_sos_leaves_the_alarm_and_parents_have_no_alarm(client, db_session):
    w = make_world(db_session)
    login(db_session, w.parent)
    alert = sos.raise_sos(db_session, DryRunGateway(), NOW, w.parent, "help", source="telegram")
    assert client.get("/api/v1/me/alarms", headers=as_user(PARENT_PHONE)).json() == []

    client.post(f"/api/v1/alerts/{alert.id}/acknowledge", headers=as_user(OWNER_PHONE))

    assert client.get("/api/v1/me/alarms", headers=as_user(OWNER_PHONE)).json() == []


def test_the_parents_help_button_raises_an_sos(client, db_session):
    w = make_world(db_session)
    login(db_session, w.parent)

    response = client.post(f"/api/v1/parents/{w.parent.id}/sos", headers=as_user(PARENT_PHONE))

    assert response.status_code == 201 and response.json()["kind"] == "sos"
    assert response.json()["details"]["source"] == "web_button"
    assert {m.member_id for m in messages(db_session, "sos_alert")} == {w.owner.id,
                                                                        w.caregiver.id}
    assert [m.parent_id for m in messages(db_session, "ack_help")] == [w.parent.id]


def test_only_the_parent_can_press_their_help_button(client, db_session):
    w = make_world(db_session)
    login(db_session, w.caregiver)
    path = f"/api/v1/parents/{w.parent.id}/sos"

    assert client.post(path, headers=as_user(OWNER_PHONE)).status_code == 403
    assert client.post(path, headers=as_user(CAREGIVER_PHONE)).status_code == 403
    assert client.post(path, headers=as_user("+919800000099")).status_code == 404
    assert db_session.query(Alert).count() == 0


def test_ops_metrics_count_sos_and_minutes_to_acknowledge(client, db_session):
    w = make_world(db_session)
    for minutes, resolution in ((3, "on_it"), (5, "false_alarm")):
        db_session.add(Alert(family_id=w.family.id, parent_id=w.parent.id, kind=AlertKind.sos,
                             status=AlertStatus.acknowledged, created_at=NOW,
                             acknowledged_at=NOW + timedelta(minutes=minutes),
                             resolution=resolution))
    db_session.add(Alert(family_id=w.family.id, parent_id=w.parent.id, kind=AlertKind.sos,
                         created_at=NOW))
    db_session.commit()

    metrics = client.get("/api/v1/ops/metrics", headers=as_user(OWNER_PHONE)).json()

    assert (metrics["sos_alerts"], metrics["sos_open"], metrics["sos_false_alarms"]) == (3, 1, 1)
    assert metrics["sos_ack_minutes_median"] == pytest.approx(4.0)
