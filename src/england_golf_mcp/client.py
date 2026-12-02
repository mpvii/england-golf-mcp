"""A thin HTTP client for the member portal.

It sends the stored cookies to the portal's own JSON endpoints and reports,
distinctly, "not signed in" (the portal answers 401/403) from "endpoint moved"
(404/5xx) and from a real network failure. Callers rely on that to tell the user
to run ``england-golf-mcp login`` rather than chasing a bug in a shaper.
"""

from __future__ import annotations

from typing import Any

import httpx

from . import pages
from .keychain import StoredSession

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/127.0 Safari/537.36"
)


class NotSignedIn(RuntimeError):
    """No usable session: the portal returned 401/403 or a login redirect."""


class PortalError(RuntimeError):
    """The portal answered with an unexpected status."""


class Portal:
    def __init__(
        self,
        session: StoredSession,
        *,
        timeout: float = 30.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.session = session
        self._client = httpx.Client(
            base_url=pages.BASE,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/json, text/plain, */*",
            },
            cookies=session.cookie_jar(),
            follow_redirects=True,
            timeout=timeout,
            transport=transport,
        )

    def __enter__(self) -> Portal:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    def _check(self, resp: httpx.Response, what: str) -> None:
        if resp.status_code in (401, 403):
            raise NotSignedIn("session is missing or expired; run `england-golf-mcp login`")
        if resp.status_code == 404:
            raise PortalError(f"{what} returned 404; the portal API may have changed")
        if resp.status_code >= 500:
            raise PortalError(f"{what} returned HTTP {resp.status_code}")
        if resp.status_code >= 400:
            raise PortalError(f"{what} returned HTTP {resp.status_code}: {resp.text[:200]}")
        # A live session that gets bounced to the login page is still expired.
        if "my-golf-login" in str(resp.url) or "igolf-login" in str(resp.url):
            raise NotSignedIn("session is missing or expired; run `england-golf-mcp login`")

    def get_json(self, path: str, *, params: dict[str, Any] | None = None) -> Any:
        resp = self._client.get(path, params=params)
        self._check(resp, path)
        return self._json(resp, path)

    def post_json(self, path: str, *, json: dict[str, Any] | None = None) -> Any:
        resp = self._client.post(path, json=json)
        self._check(resp, path)
        return self._json(resp, path)

    def get_html(self, url: str) -> str:
        resp = self._client.get(url)
        self._check(resp, url)
        return resp.text

    @staticmethod
    def _json(resp: httpx.Response, path: str) -> Any:
        try:
            return resp.json()
        except ValueError as exc:
            raise PortalError(f"{path} did not return JSON; the portal may have changed") from exc

    def check(self) -> bool:
        """Return ``True`` when the session can still reach the member API."""
        try:
            self.get_json(pages.API_SELF)
        except (NotSignedIn, PortalError):
            return False
        return True
