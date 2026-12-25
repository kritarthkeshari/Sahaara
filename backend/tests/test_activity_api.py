"""Dashboard extras (app/api/activity.py): a parent's message history and ops metrics."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.models import (
    ConsentStatus,
    InboundKind,
    InboundMessage,
    LlmCall,
    LlmCallStatus,
    LlmPurpose,
    MessageKind,
    MessageStatus,
    OutboundMessage,
    User,
)
from app.services import request_stats, worker_status
from tests.conftest import as_user
from tests.factories import CAREGIVER_PHONE, OWNER_PHONE, make_world

OWNER = as_user(OWNER_PHONE)
T0 = datetime(2026, 12, 17, 2, 30, tzinfo=UTC)


def test_messages_show_both_directions_newest_first(client, db_session):
    w = make_world(db_session)
    db_session.add_all([
        OutboundMessage(parent_id=w.parent.id, kind=MessageKind.reminder, template="dose_reminder",
                        params={"slot": "morning", "medicines": ["Amlodipine 5 mg"]},
                        status=MessageStatus.sent, sent_at=T0, created_at=T0),
        InboundMessage(provider_update_id="tg:1", parent_id=w.parent.id, kind=InboundKind.button,
                       intent="taken", intent_source="button",
                       created_at=T0 + timedelta(minutes=5)),
        OutboundMessage(parent_id=w.parent.id, kind=MessageKind.ack, template="ack_taken",
                        params={}, status=MessageStatus.sent, sent_at=T0 + timedelta(minutes=6),
                        created_at=T0 + timedelta(minutes=6)),
    ])
    db_session.commit()

    response = client.get(f"/api/v1/parents/{w.parent.id}/messages", headers=OWNER)

    assert response.status_code == 200
    items = response.json()
    assert [(i["direction"], i["kind"]) for i in items] == [
        ("out", "ack"), ("in", "button"), ("out", "reminder")]
    assert "Amlodipine 5 mg" in items[2]["text"]  # rendered as the parent saw it (Hindi)
    assert items[1]["intent"] == "taken" and items[1]["text"] is None  # reply text never stored


def test_a_reply_sorts_after_the_message_it_answers(client, db_session):
    # The bot takes its send time just before storing the reply, so sent_at can be
    # a moment earlier than the reply; the order uses when rows were stored instead.
    w = make_world(db_session)
    db_session.add_all([
        InboundMessage(provider_update_id="tg:2", parent_id=w.parent.id,
                       kind=InboundKind.command, created_at=T0),
        OutboundMessage(parent_id=w.parent.id, kind=MessageKind.consent,
                        template="consent_request", params={}, status=MessageStatus.sent,
                        sent_at=T0 - timedelta(seconds=1), created_at=T0 + timedelta(seconds=1)),
    ])
    db_session.commit()

    items = client.get(f"/api/v1/parents/{w.parent.id}/messages", headers=OWNER).json()

    assert [i["kind"] for i in items] == ["consent", "command"]  # newest first


def test_failed_sends_show_why(client, db_session):
    w = make_world(db_session, consent=ConsentStatus.pending)
    db_session.add(OutboundMessage(parent_id=w.parent.id, kind=MessageKind.reminder,
                                   template="dose_reminder",
                                   params={"slot": "night", "medicines": ["x"]},
                                   status=MessageStatus.failed,
                                   last_error="parent has not given consent"))
    db_session.commit()

    [item] = client.get(f"/api/v1/parents/{w.parent.id}/messages", headers=OWNER).json()

    assert (item["status"], item["error"]) == ("failed", "parent has not given consent")


def test_unknown_template_still_shows(client, db_session):
    w = make_world(db_session)
    db_session.add(OutboundMessage(parent_id=w.parent.id, kind=MessageKind.ack,
                                   template="retired_template", params={}))
    db_session.commit()

    [item] = client.get(f"/api/v1/parents/{w.parent.id}/messages", headers=OWNER).json()

    assert item["text"] == "(retired_template)"


def test_strangers_cannot_read_messages(client, db_session):
    w = make_world(db_session)

    response = client.get(f"/api/v1/parents/{w.parent.id}/messages",
                          headers=as_user("+919800000099"))

    assert response.status_code == 404


def add_llm_call(db, status, latency, cost="0.000100", tokens=(800, 20)):
    db.add(LlmCall(purpose=LlmPurpose.intent_classify, model="claude-haiku-5-5",
                   prompt_version="intent_v2", status=status, latency_ms=latency,
                   input_tokens=tokens[0], output_tokens=tokens[1], cost_usd=Decimal(cost)))


def test_ops_metrics_add_up(client, db_session):
    w = make_world(db_session)
    add_llm_call(db_session, LlmCallStatus.ok, 1000)
    add_llm_call(db_session, LlmCallStatus.ok, 2000)
    add_llm_call(db_session, LlmCallStatus.timeout, 3000, cost="0")
    # Not made, because the day's budget was used up: neither a call nor an error.
    add_llm_call(db_session, LlmCallStatus.over_budget, 0, cost="0", tokens=(0, 0))
    db_session.add_all([
        OutboundMessage(parent_id=w.parent.id, kind=MessageKind.ack, template="ack_taken",
                        params={}, status=MessageStatus.sent),
        OutboundMessage(parent_id=w.parent.id, kind=MessageKind.ack, template="ack_taken",
                        params={}, status=MessageStatus.failed),
    ])
    db_session.commit()

    m = client.get("/api/v1/ops/metrics", headers=OWNER).json()

    assert m["llm_calls"] == 3
    assert m["llm_by_status"] == {"ok": 2, "timeout": 1, "over_budget": 1}
    assert m["llm_by_purpose"] == {"intent_classify": 3}
    assert m["latency_ms_avg"] == 2000 and m["latency_ms_p50"] == 2000
    assert (m["input_tokens"], m["output_tokens"]) == (2400, 60)
    assert m["cost_usd"] == m["cost_today_usd"] == 0.0002
    assert m["daily_budget_usd"] == 0.25
    assert (m["llm_errors"], m["failed_sends"]) == (1, 1)
    assert m["messages_by_status"] == {"sent": 1, "failed": 1}


def test_ops_metrics_with_no_calls_yet(client, db_session):
    make_world(db_session)

    m = client.get("/api/v1/ops/metrics", headers=OWNER).json()

    assert m["llm_calls"] == 0 and m["latency_ms_avg"] is None and m["cost_usd"] == 0


def test_ops_metrics_show_the_requests_and_the_worker(client, db_session):
    make_world(db_session)
    now = datetime.now(UTC)
    for n in range(12):
        request_stats.record("GET", f"/api/v1/route-{n}", 200, 10 + n, now)
    request_stats.record("POST", "/api/v1/chat", 500, 1500, now)
    worker_status.leave_sign(db_session, now, 48, {"reminders": 1, "sends": "error"})

    m = client.get("/api/v1/ops/metrics", headers=OWNER).json()

    everything = m["all_requests"]
    assert (everything["requests"], everything["errors"], everything["slow"]) == (13, 1, 1)
    assert len(m["routes"]) == 10  # the ones to look at first
    assert m["routes"][0] == {"route": "POST /chat", "requests": 1, "errors": 1, "slow": 1,
                              "avg_ms": 1500, "max_ms": 1500}
    assert m["worker"]["running"] is True
    assert (m["worker"]["took_ms"], m["worker"]["failed_steps"]) == (48, ["sends"])


def test_only_owners_see_ops_metrics(client, db_session):
    w = make_world(db_session)
    caregiver = User(auth_uid=f"dev:{CAREGIVER_PHONE}", phone=CAREGIVER_PHONE)
    db_session.add(caregiver)
    db_session.flush()
    w.caregiver.user_id = caregiver.id
    db_session.commit()

    assert client.get("/api/v1/ops/metrics", headers=as_user(CAREGIVER_PHONE)).status_code == 403


def test_api_front_page_points_to_the_dashboard_in_development(client):
    response = client.get("/", follow_redirects=False)

    assert response.status_code == 307
    assert response.headers["location"] == "http://localhost:5173"
