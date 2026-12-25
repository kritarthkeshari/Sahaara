"""How the app itself is doing (requirement 8). No personal data in either table.

`request_counts` is a tally, not a list: open pages ask for news every 5 seconds, so a row
per request would grow by thousands a day and say little more. The logs have the single
requests, but Railway keeps those for days only.
"""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Integer, String
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class RequestCount(Base):
    """The requests one route answered with one status within one hour."""

    __tablename__ = "request_counts"

    hour: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    method: Mapped[str] = mapped_column(String(10), primary_key=True)
    route: Mapped[str] = mapped_column(String(200), primary_key=True)  # the pattern, no ids
    status: Mapped[int] = mapped_column(Integer, primary_key=True)
    requests: Mapped[int] = mapped_column(Integer)
    slow: Mapped[int] = mapped_column(Integer)  # took a second or longer
    total_ms: Mapped[int] = mapped_column(BigInteger)  # divided by `requests`: the average
    max_ms: Mapped[int] = mapped_column(Integer)


class WorkerStatus(Base):
    """One row, written at the end of every round of the worker: its sign of life."""

    __tablename__ = "worker_status"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    last_tick_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    took_ms: Mapped[int] = mapped_column(Integer)
    failed_steps: Mapped[list[str]] = mapped_column(ARRAY(String(30)))
