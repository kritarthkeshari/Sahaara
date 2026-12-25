"""Headers on every answer that tell the browser what it must not do.

    X-Content-Type-Options     take a file for what we say it is, never guess from its content
    X-Frame-Options            no other site may show this app inside its own page, where it
                               could trick someone into pressing our buttons
    Referrer-Policy            don't tell other sites the address a link was on: ours hold the
                               IDs of families
    Permissions-Policy         nothing here uses the camera, microphone or location directly
                               (choosing a photo to upload isn't covered by this)
    Strict-Transport-Security  for the next year, only ever come back over https. Browsers
                               ignore it on http, so local development isn't affected
    Cache-Control              answers from the API are health records: don't keep them

What the web page itself may load is in web_app.py. Like request_log.py, this is a layer
around the whole app (ASGI middleware), and the outermost one, so refusals have them too.
"""

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Strict-Transport-Security": "max-age=31536000",
}


class SecurityHeaders:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def answer(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.update(HEADERS)
                if scope["path"].startswith("/api/"):
                    headers.setdefault("Cache-Control", "no-store")
            await send(message)

        await self.app(scope, receive, answer)
