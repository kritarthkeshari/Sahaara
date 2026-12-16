"""The health endpoint answers, and reports the database as up.

Runs against the real Postgres container (docker compose run --rm api pytest).
"""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_reports_ok_when_database_is_up():
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": True}
