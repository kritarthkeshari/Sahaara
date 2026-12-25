"""An action that arrives twice is done once.

The web app sends every action with a key. When no answer comes, it can't know whether the
action was done: the connection can also break on the way back. So it sends the same action
again with the same key (frontend/src/api.ts).

The ID of the record an action makes is worked out from who asks, what for, and the key. The
second time it comes to the same ID, so what the first one made is found and given back. If
both arrive at the same moment, the database refuses the second record, because two can't
have the same ID.

Actions that only set something, such as "this dose is taken", need no key: doing them twice
ends the same way.
"""

import uuid
from collections.abc import Callable
from typing import Annotated

from fastapi import Header
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Base, User

# The header with the key. Without one, every request is an action of its own.
ActionKey = Annotated[str | None, Header(alias="Idempotency-Key", max_length=64)]

# uuid5 turns a text into an ID, always the same one for the same text. It wants a starting
# point, which can be any ID.
_START = uuid.UUID("3e0c7a52-6b1f-4d3a-9a58-0f6d2b7c1e94")


def id_for(user: User, action: str, key: str | None) -> uuid.UUID:
    """The ID for what this action makes. `action` names what it is about too, so the same
    key can't be mistaken for another medicine's or another parent's."""
    return uuid.uuid5(_START, f"{user.id} {action} {key}") if key else uuid.uuid4()


def once[Record: Base](db: Session, model: type[Record], record_id: uuid.UUID,
                       make: Callable[[], Record]) -> tuple[Record, bool]:
    """The record with this ID, and whether it is new. `make` creates and saves it."""
    found = db.get(model, record_id)
    if found is not None:
        return found, False
    try:
        return make(), True
    except IntegrityError:  # the same action at the same moment, and the other was faster
        db.rollback()
        found = db.get(model, record_id)
        if found is None:
            raise  # something else was wrong with it
        return found, False
