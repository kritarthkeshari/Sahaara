"""How many requests each route answered, how many failed and how long they took.

`record` adds one request to its row in `request_counts`; `summary` adds up the last 24
hours for the Ops page. Every number is counted: averages and slowest times are exact, and
there's no percentile, because a tally can't give one.
"""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import db as app_db
from app.models import RequestCount

logger = logging.getLogger(__name__)

SLOW_MS = 1000
KEEP = timedelta(days=30)


def worth_counting(route: str) -> bool:
    """Only the API's own routes. Not the files of the web app or addresses that don't
    exist, so a robot trying out addresses writes nothing to the database. And not the
    health checks, which would hide how quick the real ones are."""
    return route.startswith("/api/") and not route.startswith("/api/v1/health")


def record(method: str, route: str, status: int, ms: int, now: datetime | None = None) -> None:
    """Count one request. It never raises: a problem with counting must not touch the
    request itself."""
    hour = (now or datetime.now(UTC)).replace(minute=0, second=0, microsecond=0)
    new = insert(RequestCount).values(hour=hour, method=method, route=route, status=status,
                                      requests=1, slow=int(ms >= SLOW_MS), total_ms=ms, max_ms=ms)
    # The first request of the hour makes the row, the others add to it. One statement, so
    # two requests at the same moment both count.
    add = new.on_conflict_do_update(
        index_elements=[RequestCount.hour, RequestCount.method, RequestCount.route,
                        RequestCount.status],
        set_={"requests": RequestCount.requests + 1,
              "slow": RequestCount.slow + new.excluded.slow,
              "total_ms": RequestCount.total_ms + new.excluded.total_ms,
              "max_ms": func.greatest(RequestCount.max_ms, new.excluded.max_ms)})
    try:
        with app_db.SessionLocal() as db:
            db.execute(add)
            db.commit()
    except Exception as exc:  # noqa: BLE001
        logger.warning("could not count a request: %s", type(exc).__name__)


@dataclass
class RouteStats:
    route: str  # "GET /parents/{parent_id}/stock"
    requests: int
    errors: int  # answered with 500 or higher: our fault
    slow: int
    avg_ms: float
    max_ms: int


def by_route(db: Session, now: datetime) -> list[RouteStats]:
    """Each route over the last 24 hours, the ones that failed or took long first."""
    since = now.replace(minute=0, second=0, microsecond=0) - timedelta(hours=23)
    count = func.sum(RequestCount.requests)
    rows = db.execute(
        select(RequestCount.method, RequestCount.route, count,
               func.coalesce(count.filter(RequestCount.status >= 500), 0),
               func.sum(RequestCount.slow),
               func.sum(RequestCount.total_ms) / count,
               func.max(RequestCount.max_ms))
        .where(RequestCount.hour >= since)
        .group_by(RequestCount.method, RequestCount.route)).all()
    routes = [RouteStats(route=f"{method} {route.removeprefix('/api/v1')}", requests=n,
                         errors=errors, slow=slow, avg_ms=float(avg), max_ms=slowest)
              for method, route, n, errors, slow, avg, slowest in rows]
    return sorted(routes, key=lambda r: (r.errors, r.avg_ms), reverse=True)


def total(routes: list[RouteStats]) -> RouteStats:
    """All routes together."""
    n = sum(r.requests for r in routes)
    return RouteStats(route="all", requests=n, errors=sum(r.errors for r in routes),
                      slow=sum(r.slow for r in routes),
                      avg_ms=sum(r.avg_ms * r.requests for r in routes) / n if n else 0,
                      max_ms=max((r.max_ms for r in routes), default=0))


def delete_old(db: Session, now: datetime) -> int:
    return db.execute(delete(RequestCount).where(RequestCount.hour < now - KEEP)).rowcount
