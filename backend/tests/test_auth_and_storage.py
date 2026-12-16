"""Login stand-in (app/auth.py) and file storage (app/services/storage.py)."""

import pytest
from sqlalchemy import func, select

from app.config import get_settings
from app.models import User
from app.services.storage import LocalFileStore
from tests.conftest import as_user


def test_dev_login_creates_the_user_once(client, db_session):
    for _ in range(2):
        assert client.get("/api/v1/families", headers=as_user("+919800000001")).status_code == 200

    count = db_session.scalar(select(func.count()).select_from(User)
                              .where(User.auth_uid == "dev:+919800000001"))
    assert count == 1


def test_requests_without_login_are_refused(client):
    assert client.get("/api/v1/families").status_code == 401


def test_production_refuses_the_dev_login(client, monkeypatch):
    # The stand-in must never work on the live site.
    monkeypatch.setattr(get_settings(), "app_env", "production")

    response = client.get("/api/v1/families", headers=as_user("+919800000001"))

    assert response.status_code == 401


def test_store_saves_and_reads_back(tmp_path):
    store = LocalFileStore(tmp_path)
    store.save("prescriptions/abc.jpg", b"jpeg-bytes")

    assert store.read("prescriptions/abc.jpg") == b"jpeg-bytes"


@pytest.mark.parametrize("key", ["../outside.jpg", "prescriptions/../../outside.jpg"])
def test_store_refuses_keys_that_escape_its_folder(tmp_path, key):
    with pytest.raises(ValueError):
        LocalFileStore(tmp_path / "uploads").save(key, b"x")
