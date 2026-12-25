"""Reading an uploaded photo: one reader at a time, and no photo forgotten.

The API reads a photo right after the upload has been answered. If it is stopped in the
middle (a new release, a crash), the photo would say "Reading…" for ever. So a reading is
claimed first, with the time it started, and the worker takes over the ones nobody
finished (worker/main.py). Prescriptions and lab reports work the same way: both tables
have the same columns for it, and use the same words for `status`.
"""

from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import and_, or_, select, update
from sqlalchemy.orm import Session

from app.models import LabReport, Prescription

Photo = Prescription | LabReport

# Claude gets 30 seconds per try and at most 3 tries, so after this long nobody is still at it.
CUT_OFF_AFTER = timedelta(minutes=5)
# The API starts within a second of the upload. The worker leaves it that long and more.
START_WITHIN = timedelta(minutes=1)
# A photo that stops the program every time must not do so for ever.
MAX_ATTEMPTS = 3


def was_cut_off(model: type[Photo], now: datetime):
    """The condition for "someone started reading this and never finished"."""
    return and_(model.status == "extracting",
                or_(model.read_started_at.is_(None),
                    model.read_started_at < now - CUT_OFF_AFTER))


def claim(db: Session, model: type[Photo], photo_id: UUID, now: datetime) -> Photo | None:
    """Take a photo for reading. None if it isn't waiting, or someone else has it already.

    One UPDATE both checks and claims, so of two readers at the same moment only one gets it.
    The commit gives the database connection back: reading takes a while and needs none.
    """
    photo = db.scalar(
        update(model)
        .where(model.id == photo_id, or_(model.status == "uploaded", was_cut_off(model, now)))
        .values(status="extracting", read_started_at=now, read_attempts=model.read_attempts + 1)
        .returning(model).execution_options(populate_existing=True))
    db.commit()
    return photo


def still_mine(db: Session, photo: Photo, started_at: datetime) -> bool:
    """Whether the result may be saved: nobody rejected the photo or took it over while it
    was being read. Holds the row, so that stays true until the commit."""
    db.refresh(photo, with_for_update=True)
    return photo.status == "extracting" and photo.read_started_at == started_at


def left_behind(db: Session, model: type[Photo], now: datetime) -> list[UUID]:
    """Photos nobody is reading: never started, or cut off."""
    never_started = and_(model.status == "uploaded", model.created_at < now - START_WITHIN)
    return list(db.scalars(select(model.id)
                           .where(or_(never_started, was_cut_off(model, now)),
                                  model.read_attempts < MAX_ATTEMPTS)
                           .order_by(model.created_at)))


def give_up(db: Session, model: type[Photo], now: datetime) -> int:
    """After the last attempt the photo counts as unreadable: the earner types it in."""
    given_up = db.execute(update(model)
                          .where(was_cut_off(model, now), model.read_attempts >= MAX_ATTEMPTS)
                          .values(status="failed")).rowcount
    db.commit()
    return given_up
