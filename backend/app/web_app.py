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
            return await super().get_response(path, scope)
        except HTTPException as error:
            if error.status_code != 404 or not is_page(path):
                raise
            return await super().get_response("index.html", scope)
