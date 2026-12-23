"""The production web app: a page's own address opens the app, a missing file is a 404."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.web_app import WebApp, is_page

INDEX = "<title>CareBridge</title>"


@pytest.fixture
def client(tmp_path):
    (tmp_path / "index.html").write_text(INDEX, encoding="utf-8")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("// the app", encoding="utf-8")
    app = FastAPI()
    app.mount("/", WebApp(directory=tmp_path, html=True))
    return TestClient(app)


@pytest.mark.parametrize("address", ["/", "/signin", "/family/8473f44c/parents/6a304698/medicines"])
def test_every_page_address_opens_the_app(client, address):
    response = client.get(address)
    assert response.status_code == 200
    assert response.text == INDEX


def test_a_real_file_is_served_as_itself(client):
    response = client.get("/assets/app.js")
    assert response.status_code == 200
    assert response.text == "// the app"


@pytest.mark.parametrize("address", ["/assets/missing.js", "/favicon.ico", "/api/v1/nope", "/api"])
def test_missing_files_and_api_addresses_stay_404(client, address):
    assert client.get(address).status_code == 404


def test_only_addresses_without_a_file_ending_are_pages():
    assert is_page("family/8473f44c/alerts")
    assert not is_page("assets/logo.svg")
    assert not is_page("api/v1/families")
