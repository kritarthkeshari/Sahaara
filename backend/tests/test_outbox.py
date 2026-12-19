"""The outbox (app/services/outbox.py): who may get what, and immediate delivery."""

from datetime import UTC, datetime

from app.models import ConsentStatus, MessageKind, MessageStatus, OutboundMessage
from app.services import outbox
from app.services.messaging import DryRunGateway, GatewayError
from tests.factories import OWNER_CHAT, PARENT_CHAT, make_world

NOW = datetime(2026, 12, 17, 3, 0, tzinfo=UTC)


def queue(db, **fields):
    message = OutboundMessage(template="ack_taken", params={}, **fields)
    db.add(message)
    db.commit()
    return message


def test_reminders_need_consent_but_the_consent_question_does_not(db_session):
    w = make_world(db_session, consent=ConsentStatus.pending)
    reminder = queue(db_session, parent_id=w.parent.id, kind=MessageKind.reminder)
    question = queue(db_session, parent_id=w.parent.id, kind=MessageKind.consent)
    gateway = DryRunGateway()

    assert outbox.send_queued(db_session, gateway, NOW) == {"sent": 1, "retry": 0, "failed": 1}
    assert reminder.last_error == "parent has not given consent"
    assert question.status == MessageStatus.sent
    assert [m["to"] for m in gateway.sent] == [str(PARENT_CHAT)]


def test_not_connected_to_telegram_fails_with_a_reason(db_session):
    w = make_world(db_session, linked=False)
    message = queue(db_session, member_id=w.owner.id, kind=MessageKind.alert)

    outbox.send_queued(db_session, DryRunGateway(), NOW)

    assert message.status == MessageStatus.failed
    assert message.last_error == "family member has not connected Telegram"


def test_deliver_now_records_and_sends_with_its_own_id_as_button_ref(db_session):
    w = make_world(db_session)
    gateway = DryRunGateway()

    outcome = outbox.deliver_now(db_session, gateway, NOW, kind=MessageKind.alert,
                                 template="sos_alert", member=w.owner,
                                 params={"parent_name": "Ma", "text": "help",
                                         "phone": "+919800000002"})

    assert outcome == "sent"
    [message] = db_session.query(OutboundMessage).all()
    assert message.status == MessageStatus.sent
    assert gateway.sent[0]["to"] == str(OWNER_CHAT)
    assert gateway.sent[0]["ref"] == str(message.id)


class PermanentFailure:
    def send_template(self, to, template, language, params, ref=None):
        raise GatewayError("telegram 403: Forbidden: bot was blocked by the user",
                           permanent=True)


def test_permanent_errors_fail_at_once(db_session):
    w = make_world(db_session)
    message = queue(db_session, parent_id=w.parent.id, kind=MessageKind.ack)

    assert outbox.send_queued(db_session, PermanentFailure(), NOW)["failed"] == 1
    assert message.attempts == 1
    assert "blocked" in message.last_error
