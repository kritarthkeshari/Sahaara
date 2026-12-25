"""The checks on every uploaded file (app/api/uploads.py)."""

from io import BytesIO

import pytest
from PIL import Image

from app.api.uploads import file_type
from app.models import Prescription
from tests.conftest import as_user
from tests.factories import OWNER_PHONE, make_world

EARNER = as_user(OWNER_PHONE)


def real_photo(kind: str) -> bytes:
    file = BytesIO()
    Image.new("RGB", (4, 4), "white").save(file, kind)
    return file.getvalue()


@pytest.mark.parametrize("kind, expected", [("JPEG", "image/jpeg"), ("PNG", "image/png"),
                                            ("WEBP", "image/webp"), ("GIF", None)])
def test_real_photos_are_recognised(kind, expected):
    assert file_type(real_photo(kind)) == expected


@pytest.mark.parametrize("data, expected", [
    (b"%PDF-1.7 ...", "application/pdf"),
    (b"<script>alert(1)</script>", None),
    (b"<svg onload='alert(1)'/>", None),
    (b"MZ\x90\x00", None),  # a Windows program
    (b"RIFF\x00\x00\x00\x00WAVE", None),  # begins like a WebP, but it's a sound
    (b"\xff\xd8", None),  # cut off
    (b"", None),
])
def test_what_is_not_a_photo_is_not_called_one(data, expected):
    assert file_type(data) == expected


@pytest.fixture
def world(db_session, monkeypatch):
    monkeypatch.setattr("app.services.prescription_flow.run_extraction", lambda photo_id: None)
    return make_world(db_session)


def upload(client, world, data, claimed="image/jpeg"):
    return client.post(f"/api/v1/parents/{world.parent.id}/prescriptions", headers=EARNER,
                       files={"file": ("photo.jpg", data, claimed)})


def test_a_web_page_that_calls_itself_a_photo_is_refused(client, db_session, world):
    refusal = upload(client, world, b"<html><script>alert(1)</script></html>")

    assert refusal.status_code == 415
    assert refusal.json()["detail"] == "Upload a JPEG, PNG or WebP photo"
    assert db_session.query(Prescription).count() == 0


def test_the_real_type_is_saved_whatever_the_phone_called_it(client, db_session, world):
    # A PNG named photo.jpg: Claude refuses a picture whose type is given wrongly.
    photo = real_photo("PNG")

    assert upload(client, world, photo).status_code == 202

    saved = db_session.query(Prescription).one()
    assert saved.mime_type == "image/png" and saved.file_key.endswith(".png")
    file = client.get(f"/api/v1/prescriptions/{saved.id}/file", headers=EARNER)
    assert file.headers["content-type"] == "image/png" and file.content == photo


def test_a_photo_with_no_type_at_all_is_fine(client, world):
    assert upload(client, world, real_photo("WEBP"), claimed="").status_code == 202
