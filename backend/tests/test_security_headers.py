"""The headers on every answer (app/security_headers.py), and no API docs in production."""

import pytest
from fastapi import FastAPI
from fastapi.responses import Response
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import app as real_app
from app.main import docs_for
from app.request_limits import RequestLimits
from app.request_log import RequestLog
from app.security_headers import HEADERS, SecurityHeaders
from tests.conftest import as_user
from tests.factories import OWNER_PHONE, make_world


def assert_protected(response):
    assert {name: response.headers.get(name) for name in HEADERS} == HEADERS


@pytest.mark.parametrize("path, headers, status", [
    ("/api/v1/health", {}, 200),
    ("/api/v1/me", as_user(OWNER_PHONE), 200),
    ("/api/v1/me", {}, 401),
    ("/api/v1/nope", {}, 404),
    ("/api/v1/parents/not-an-id/stock", as_user(OWNER_PHONE), 422),
])
def test_every_answer_of_the_api_has_them(client, db_session, path, headers, status):
    make_world(db_session)
    response = client.get(path, headers=headers)

    assert response.status_code == status
    assert_protected(response)
    assert response.headers["Cache-Control"] == "no-store"


@pytest.fixture
def small_app(db_session):
    """An app with the same three layers, that allows 2 requests a minute."""
    inner = FastAPI()

    @inner.get("/api/v1/photo")
    def photo() -> Response:
        return Response(b"...", headers={"Cache-Control": "private, no-store"})

    @inner.get("/api/v1/broken")
    def broken():
        raise RuntimeError

    @inner.get("/page")
    def page() -> str:
        return "a page"

    layers = SecurityHeaders(RequestLimits(RequestLog(inner), per_minute=2, max_bytes=1000))
    return TestClient(layers)


def test_an_error_and_a_refusal_at_the_door_have_them_too(small_app):
    answers = [small_app.get("/api/v1/broken") for _ in range(3)]

    assert [a.status_code for a in answers] == [500, 500, 429]
    for answer in answers:
        assert_protected(answer)


def test_what_a_route_says_about_keeping_its_answer_stays(small_app):
    assert small_app.get("/api/v1/photo").headers["Cache-Control"] == "private, no-store"
    assert "Cache-Control" not in small_app.get("/page").headers  # pages decide for themselves


def test_they_are_the_outermost_layer_of_the_real_app():
    assert real_app.user_middleware[0].cls is SecurityHeaders


# --- The API docs ---------------------------------------------------------------------------

@pytest.mark.parametrize("app_env, status", [("development", 200), ("production", 404),
                                             ("prodution", 404)])  # a typo is still not open
def test_the_docs_are_for_development_only(app_env, status):
    settings = Settings(app_env=app_env, database_url=get_settings().database_url)
    client = TestClient(FastAPI(**docs_for(settings)))

    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == status
