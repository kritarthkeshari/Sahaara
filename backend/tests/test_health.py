"""The health endpoint answers, and reports the database as up.

Runs against the real Postgres container (docker compose run --rm api pytest).
"""

from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app

client = TestClient(app)


def test_health_reports_ok_when_database_is_up():
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": True, "release": None}


def test_health_returns_503_when_database_is_down(monkeypatch):
    # Railway and Docker treat a non-200 as unhealthy, so a dead database must
    # not be hidden behind a 200.
    monkeypatch.setattr("app.api.health.database_is_up", lambda: False)

    response = client.get("/api/v1/health")

    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": False, "release": None}


def test_health_says_which_release_is_running(monkeypatch):
    monkeypatch.setattr(get_settings(), "railway_git_commit_sha",
                        "7be9e32f00000000000000000000000000000000")

    assert client.get("/api/v1/health").json()["release"] == "7be9e32"
