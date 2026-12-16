"""Start links (app/services/linking.py)."""

import pytest

from app.config import get_settings
from app.models import Parent
from app.services import linking
from tests.factories import make_world


@pytest.fixture(autouse=True)
def bot_username(monkeypatch):
    monkeypatch.setattr(get_settings(), "telegram_bot_username", "test_bot")


def test_parent_and_member_links_have_different_prefixes(db_session):
    w = make_world(db_session, linked=False)

    parent_url = linking.start_link(db_session, w.parent)
    member_url = linking.start_link(db_session, w.owner)

    assert parent_url == f"https://t.me/test_bot?start=p_{w.parent.telegram_link_token}"
    assert member_url.startswith("https://t.me/test_bot?start=m_")
    assert linking.start_link(db_session, w.parent) == parent_url  # stable until used


def test_code_finds_the_right_person(db_session):
    w = make_world(db_session, linked=False)
    linking.start_link(db_session, w.parent)

    assert linking.find_by_code(db_session, f"p_{w.parent.telegram_link_token}") is w.parent
    assert linking.find_by_code(db_session, f"m_{w.parent.telegram_link_token}") is None
    assert linking.find_by_code(db_session, "nonsense") is None
    assert linking.find_by_code(db_session, "x_abc") is None


def test_linking_uses_up_the_token(db_session):
    w = make_world(db_session, linked=False)
    linking.start_link(db_session, w.parent)
    code = f"p_{w.parent.telegram_link_token}"

    linking.link_chat(db_session, w.parent, 5555)

    assert w.parent.telegram_chat_id == 5555
    assert w.parent.telegram_link_token is None
    assert linking.find_by_code(db_session, code) is None  # a leaked link is now useless


def test_a_chat_moves_from_one_parent_to_another(db_session):
    w1 = make_world(db_session)
    other = Parent(family=w1.family, name="Second parent", phone="+919800000004")
    db_session.add(other)
    db_session.commit()

    linking.link_chat(db_session, other, w1.parent.telegram_chat_id)

    assert other.telegram_chat_id is not None
    assert w1.parent.telegram_chat_id is None


def test_no_username_means_no_link(db_session, monkeypatch):
    monkeypatch.setattr(get_settings(), "telegram_bot_username", "")
    w = make_world(db_session)

    with pytest.raises(ValueError):
        linking.start_link(db_session, w.parent)
