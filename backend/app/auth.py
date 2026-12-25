"""Who is calling the API.

The plan (SCOPE S1) is Firebase phone-OTP login: the browser sends a Firebase ID
token and the API verifies it. Until Firebase is set up, there's a stand-in that
works **only in local development and tests**:

    X-Dev-User: +919800000001

In production (APP_ENV=production) every request without real login is refused
with 401, so the app can't go live without authentication by mistake.
"""

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import User


def get_current_user(
    db: Session = Depends(get_db),
    x_dev_user: str | None = Header(default=None),
) -> User:
    if not get_settings().is_development:
        # Firebase verification comes with the deploy step.
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Login is not configured")
    if not x_dev_user or not x_dev_user.strip():
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not logged in")

    # Same normalising as phone numbers typed into forms, so invites match.
    phone = x_dev_user.strip().replace(" ", "").replace("-", "")
    auth_uid = f"dev:{phone}"
    user = db.scalar(select(User).where(User.auth_uid == auth_uid))
    if user is None:
        # A new login's first page can send two requests at once: the second one adds nothing.
        db.execute(insert(User).values(auth_uid=auth_uid, phone=phone).on_conflict_do_nothing())
        db.commit()
        user = db.scalar(select(User).where(User.auth_uid == auth_uid))
    return user
