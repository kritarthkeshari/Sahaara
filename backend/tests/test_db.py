"""Database helpers: the health probe and the per-request session."""

from sqlalchemy import create_engine

import app.db as db


def test_database_is_up_with_the_real_database():
    assert db.database_is_up() is True


def test_database_is_up_returns_false_when_postgres_is_unreachable(monkeypatch):
    # Port 1 on localhost: nothing listens there, so the connection is refused.
    dead_engine = create_engine("postgresql+psycopg://x:y@127.0.0.1:1/none")
    monkeypatch.setattr(db, "engine", dead_engine)

    assert db.database_is_up() is False


def test_get_db_always_closes_the_session(monkeypatch):
    class FakeSession:
        closed = False

        def close(self):
            self.closed = True

    fake = FakeSession()
    monkeypatch.setattr(db, "SessionLocal", lambda: fake)

    sessions = db.get_db()
    assert next(sessions) is fake
    sessions.close()  # what FastAPI does when the request finishes

    assert fake.closed
