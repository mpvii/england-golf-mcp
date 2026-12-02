from __future__ import annotations

import httpx
import pytest

from england_golf_mcp import pages
from england_golf_mcp.client import NotSignedIn, Portal, PortalError
from england_golf_mcp.keychain import StoredSession


def _session() -> StoredSession:
    return StoredSession(
        cookies=[
            {"name": ".ASPXAUTH", "value": "x", "domain": "members.whsplatform.englandgolf.org"}
        ]
    )


def _portal(handler) -> Portal:
    return Portal(_session(), transport=httpx.MockTransport(handler))


def test_403_means_not_signed_in():
    portal = _portal(lambda req: httpx.Response(403, text="forbidden"))
    with pytest.raises(NotSignedIn):
        portal.get_html(pages.PROFILE)
    assert portal.check() is False


def test_login_page_counts_as_not_signed_in():
    portal = _portal(lambda req: httpx.Response(200, text="<html>login</html>", request=req))
    # The portal guards member pages by redirecting to the login URL; if a
    # response ever comes back on that URL, treat it as a dead session.
    with pytest.raises(NotSignedIn):
        portal.get_html(pages.LOGIN)


def test_404_is_a_layout_error():
    portal = _portal(lambda req: httpx.Response(404))
    with pytest.raises(PortalError):
        portal.get_html(pages.PROFILE)


def test_200_passes_through_and_sets_cookie():
    def handler(req: httpx.Request) -> httpx.Response:
        assert req.headers["Cookie"] == ".ASPXAUTH=x"
        if req.url.path == pages.API_SELF:
            return httpx.Response(200, json={"MemberUid": "u"}, request=req)
        return httpx.Response(200, text="<html>ok</html>", request=req)

    portal = _portal(handler)
    assert portal.get_html(pages.PROFILE) == "<html>ok</html>"
    assert portal.check() is True


def test_check_is_false_for_non_json():
    portal = _portal(lambda req: httpx.Response(200, text="<html>login</html>", request=req))
    assert portal.check() is False
