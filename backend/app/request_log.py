"""Every request gets an ID, a log line and a count, and an answer even when something breaks.

The ID is in each log line written for that request, in the answer's `X-Request-ID` header,
and in the error message the web app shows. So a screenshot of the error is enough to find
what happened.

This is ASGI middleware: a layer around the whole app. The server calls it with `scope`
(what was asked), `receive` (reads the request) and `send` (writes the answer); it hands
all three on, with its own `answer` in place of `send` to see what goes out.
"""

import logging
import re
import secrets
import time

from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.logging_config import request_id
from app.services import request_stats
from app.services.request_stats import SLOW_MS

logger = logging.getLogger("api")

BROKEN = "Something went wrong on our side. Please try again."

# Railway gives each request an ID of its own, also shown in its network logs.
_RAILWAY_ID = re.compile(r"[A-Za-z0-9_-]{8,64}")


def pick_id(headers: Headers) -> str:
    """Railway's ID if there is one, else a new one. The header could be sent by anyone, so
    it only counts if it looks like an ID."""
    given = headers.get("x-railway-request-id", "")
    return given if _RAILWAY_ID.fullmatch(given) else secrets.token_hex(6)


def route_of(scope: Scope) -> str:
    """The pattern of the address, such as "/api/v1/parents/{parent_id}/stock". The address
    itself holds a record's ID, so every parent would look like a route of their own."""
    route = scope.get("route")
    if route is not None:
        return route.path
    return "(no such address)" if scope["path"].startswith("/api") else "(web app)"


def level_for(method: str, status: int, ms: int) -> int:
    """Open pages ask for news every 5 seconds. A line for each of those would bury the
    rest, so a read that went well and fast only shows with LOG_LEVEL=DEBUG."""
    if status >= 500:
        return logging.ERROR
    if method in ("GET", "HEAD") and status < 400 and ms < SLOW_MS:
        return logging.DEBUG
    return logging.INFO


def log_request(method: str, route: str, status: int, ms: int) -> None:
    logger.log(level_for(method, status, ms), "%s %s %d %d ms", method, route, status, ms,
               extra={"fields": {"method": method, "route": route, "status": status, "ms": ms}})


class RequestLog:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":  # the server starting or stopping
            await self.app(scope, receive, send)
            return

        own_id = pick_id(Headers(scope=scope))
        request_id.set(own_id)
        start = time.perf_counter()
        status = None  # nothing has been answered yet
        ms = None  # the answer isn't complete yet

        async def answer(message: Message) -> None:
            nonlocal status, ms
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = own_id
            await send(message)
            # The last piece is out, so this is how long the person waited. Work that goes
            # on after the answer, such as reading a photo, doesn't count.
            if message["type"] == "http.response.body" and not message.get("more_body"):
                ms = round((time.perf_counter() - start) * 1000)
                log_request(scope["method"], route_of(scope), status, ms)

        try:
            await self.app(scope, receive, answer)
        except Exception:  # noqa: BLE001 - whatever it was, log it and still answer
            logger.exception("unhandled error")
            if status is None:
                await JSONResponse({"detail": BROKEN}, status_code=500)(scope, receive, answer)

        # Counted last, when the request has given its own database connection back. If each
        # one needed a second connection while holding the first, a busy moment could take
        # them all, with every request waiting for another.
        route = route_of(scope)
        if ms is not None and request_stats.worth_counting(route):
            await run_in_threadpool(request_stats.record, scope["method"], route, status, ms)
