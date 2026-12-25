"""Refuses what no page of ours sends: far too many requests, or a far too big one.

This is at the door, before anyone knows which login it is, so that one visitor (or a
script) can't slow the app down for everyone else. The limits that belong to a login and are
about money are in services/limits.py.

The counts are in this process's memory. That is right for one API service; two would each
count for themselves.

Like request_log.py, this is a layer around the whole app (ASGI middleware).
"""

import logging
import re
import time
from collections import Counter

from fastapi import HTTPException, status
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("api")

# Help must always get through: the parent's call, and the alarm on the family's pages.
NEVER_REFUSED = re.compile(r"/api/v1/(parents/[^/]+/sos|me/alarms)")

TOO_MANY = "Too many requests at once. Please wait a minute and try again."
TOO_BIG = "This is too big to send."


def visitor(scope: Scope) -> str:
    """The visitor's address. In production every request comes in through Railway's proxy,
    which passes the visitor's own address on in this header."""
    return Headers(scope=scope).get("x-real-ip") or (scope.get("client") or ["unknown"])[0]


class RequestLimits:
    def __init__(self, app: ASGIApp, per_minute: int, max_bytes: int) -> None:
        self.app = app
        self.per_minute = per_minute
        self.max_bytes = max_bytes
        self.minute = 0
        self.counts: Counter[str] = Counter()

    def too_many(self, who: str, now: float) -> bool:
        """Count one request. Each minute starts again from nothing, for everyone."""
        minute = int(now // 60)
        if minute != self.minute:
            self.minute, self.counts = minute, Counter()
        self.counts[who] += 1
        if self.counts[who] == self.per_minute + 1:  # once a minute, not for every one
            logger.warning("one visitor sent more than %d requests in a minute", self.per_minute)
        return self.counts[who] > self.per_minute

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":  # the server starting or stopping
            await self.app(scope, receive, send)
            return

        now = time.time()
        if self.too_many(visitor(scope), now) and not NEVER_REFUSED.fullmatch(scope["path"]):
            refusal = JSONResponse({"detail": TOO_MANY}, status.HTTP_429_TOO_MANY_REQUESTS,
                                   headers={"Retry-After": str(60 - int(now) % 60)})
            await refusal(scope, receive, send)
            return

        size = 0

        async def read() -> Message:
            """The next piece of the request. A big one comes in many pieces, so this stops
            it as soon as it's too much, whatever size it claimed to be."""
            nonlocal size
            message = await receive()
            size += len(message.get("body", b""))
            if size > self.max_bytes:
                raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, TOO_BIG)
            return message

        await self.app(scope, read, send)
