"""What every uploaded file goes through before it is saved."""

from collections.abc import Collection
from datetime import UTC, datetime

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import User
from app.services import limits


def file_type(data: bytes) -> str | None:
    """What the file really is, by the first bytes every file of that kind has. Its name and
    the type the browser gives say only what someone called it."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    return None


def read_file(file: UploadFile, allowed: Collection[str], wanted: str) -> tuple[bytes, str]:
    """The file and its real type. `wanted` is what to upload instead, if it isn't allowed."""
    limit = get_settings().max_upload_bytes
    data = file.file.read(limit + 1)
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The file is empty")
    if len(data) > limit:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "File is over 10 MB")
    kind = file_type(data)
    if kind not in allowed:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, wanted)
    return data, kind


def check_daily_limit(db: Session, user: User) -> None:
    limit = get_settings().upload_daily_limit
    if limits.uploads_today(db, user, datetime.now(UTC)) >= limit:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            f"That's {limit} uploads today, the most for one day. "
                            "You can upload again after midnight.")
