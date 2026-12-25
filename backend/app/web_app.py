"""Serves the built React app in production (the Dockerfile copies it to app/static).

The web app has many pages with addresses of their own (/family/..., /parent/...) but
only one HTML file: the browser reads the address and draws the right page. So when
someone opens, reloads or bookmarks such an address, the answer is index.html.
"""

from pathlib import PurePath

from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

# What the page may load and do (Content-Security-Policy). Everything comes from this app's own
# address, so if someone ever got a script into the page, for example through a name they
# typed, the browser would refuse to run it.
PAGE_RULES = "; ".join([
    "default-src 'self'",
    "img-src 'self' blob: data:",  # blob: photos fetched with the login; data: small icons
    "font-src 'self' data:",
    "object-src 'none'",
    "base-uri 'none'",
    "form-action 'self'",
    "frame-ancestors 'none'",
])

# The build puts scripts, styles and fonts in assets/, with a name that changes whenever the
# content does. So the browser may keep those. Everything else, index.html above all, is
# asked for again each time: an old one would ask for scripts a new release no longer has.
KEEP = "public, max-age=31536000, immutable"
ASK_AGAIN = "no-cache"


def is_page(path: str) -> bool:
    """Whether a missing file is one of the app's pages.

    A missing script or image must stay a 404, because HTML in its place would hide the
    mistake. The same goes for an /api address that doesn't exist.
    """
    parts = PurePath(path).parts
    return not PurePath(path).suffix and (not parts or parts[0] != "api")


class WebApp(StaticFiles):
    async def get_response(self, path: str, scope: Scope) -> Response:
        try:
            response = await super().get_response(path, scope)
        except HTTPException as error:
            if error.status_code != 404 or not is_page(path):
                raise
            response = await super().get_response("index.html", scope)
        response.headers["Content-Security-Policy"] = PAGE_RULES
        in_assets = PurePath(path).parts[:1] == ("assets",)
        response.headers["Cache-Control"] = KEEP if in_assets else ASK_AGAIN
        return response
