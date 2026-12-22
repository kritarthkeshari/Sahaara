"""The local long-polling runner (worker/telegram_poll.py)."""

import pytest

from worker import telegram_poll


class FakeGateway:
    def __init__(self, updates):
        self.updates = updates
        self.offsets = []

    def get_updates(self, offset):
        self.offsets.append(offset)
        return self.updates


def test_each_update_is_handled_and_the_offset_moves_on(db_session, monkeypatch):
    handled = []
    monkeypatch.setattr(telegram_poll.replies, "handle_update",
                        lambda db, update, gateway, now: handled.append(update["update_id"]))
    gateway = FakeGateway([{"update_id": 10}, {"update_id": 11}])

    assert telegram_poll.poll_once(gateway, offset=None) == 12
    assert handled == [10, 11]
    assert gateway.offsets == [None]


def test_a_failing_update_does_not_stop_the_rest(db_session, monkeypatch, caplog):
    def handle(db, update, gateway, now):
        if update["update_id"] == 10:
            raise RuntimeError("boom")
        return "ok"

    monkeypatch.setattr(telegram_poll.replies, "handle_update", handle)

    assert telegram_poll.poll_once(FakeGateway([{"update_id": 10}, {"update_id": 11}]), 3) == 12
    assert "update 10 failed" in caplog.text


def test_no_updates_keeps_the_offset(db_session):
    assert telegram_poll.poll_once(FakeGateway([]), offset=7) == 7


def test_the_bot_does_not_start_while_telegram_is_switched_off(chat_mode):
    with pytest.raises(SystemExit, match="switched off"):
        telegram_poll.main()
