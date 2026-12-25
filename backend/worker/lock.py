"""Only one worker does a job at a time.

Two workers can run side by side for a moment, when a new release starts before the old one
has stopped, or by mistake. Both would find the same dose due and remind the parent twice.

Postgres keeps the lock, because the two may be on different machines. It belongs to the
connection, so if a worker dies, its lock is gone too and nobody has to clear it.
"""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import func, select

from app import db as app_db

# Postgres names such a lock by a number. Any number does, as long as each job has its own.
LOCKS = {"reminders": 1, "photos": 2, "clean_up": 3}


@contextmanager
def only_one(job: str) -> Iterator[bool]:
    """`with only_one("reminders") as mine:` gives True, or False if another worker is at it."""
    number = LOCKS[job]
    # AUTOCOMMIT: the connection only holds the lock, no transaction stays open meanwhile.
    with app_db.engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        mine = connection.scalar(select(func.pg_try_advisory_lock(number)))
        try:
            yield mine
        finally:
            if mine:
                connection.execute(select(func.pg_advisory_unlock(number)))
