"""Database connection.

One SQLAlchemy engine for the whole process, and a new session per request
(API) or per job (worker).
"""

from collections.abc import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

engine = create_engine(
    get_settings().database_url,
    pool_pre_ping=True,  # check a connection still works before using it
    hide_parameters=True,  # an error names the query, never the values in it
    # Nothing waits for the database for ever. A request that can't be answered ends with an
    # error after seconds, so the page can say so instead of hanging.
    # Up to 40 connections, one for each thread that answers requests (FastAPI has 40), so no
    # request waits for another's. 5 stay open; the others are closed when it's quiet again.
    pool_size=5,
    max_overflow=35,
    pool_timeout=10,  # seconds to wait for a free connection
    connect_args={
        "connect_timeout": 5,  # seconds to open one
        "tcp_user_timeout": 20_000,  # ms until a connection that went silent counts as lost
        # ms for one query, and for a row that another request is changing right now
        "options": "-c statement_timeout=15000 -c lock_timeout=10000",
    },
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """Parent class for all database tables (models)."""


def get_db() -> Iterator[Session]:
    """FastAPI dependency: open a session for one request, always close it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def database_is_up() -> bool:
    """Return True if Postgres answers a trivial query."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
