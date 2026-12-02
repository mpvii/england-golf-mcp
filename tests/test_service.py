from __future__ import annotations

import json

import httpx
import pytest

from england_golf_mcp import pages, service
from england_golf_mcp.client import NotSignedIn, Portal
from england_golf_mcp.keychain import StoredSession

SELF = {
    "MemberUid": "uid-1",
    "FirstName": "Alex",
    "LastName": "Golfer",
    "HomeClub": {"ClubName": "Example Golf Club"},
}
HANDICAP = {"HandicapIndexText": "6.1", "LowHandicapIndexText": "2.9", "ExplanationDetail": {}}
SCORES = {
    "TotalCount": 1,
    "Scores": [
        {
            "PlayDate": "15/11/2026",
            "CourseName": "Example Golf Club",
            "HCDiff": "5.3",
            "AdjustedGross": 72,
        }
    ],
}


def _portal(handler) -> Portal:
    session = StoredSession(cookies=[{"name": "a", "value": "b"}])
    return Portal(session, transport=httpx.MockTransport(handler))


def _router(seen: list[httpx.Request]):
    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        path = req.url.path
        if path == pages.API_SELF:
            return httpx.Response(200, json=SELF, request=req)
        if path == pages.API_HANDICAP:
            return httpx.Response(200, json=HANDICAP, request=req)
        if path == pages.API_SCORES:
            return httpx.Response(200, json=SCORES, request=req)
        if path == pages.API_COMPETITIONS:
            return httpx.Response(200, json=[], request=req)
        return httpx.Response(404, request=req)

    return handler


def test_profile_uses_get_self(monkeypatch):
    seen: list[httpx.Request] = []
    monkeypatch.setattr(service, "_portal", lambda: _portal(_router(seen)))
    out = service.profile()
    assert out["home_club"] == "Example Golf Club"
    assert seen[0].url.path == pages.API_SELF


def test_handicap_posts_member_uid(monkeypatch):
    seen: list[httpx.Request] = []
    monkeypatch.setattr(service, "_portal", lambda: _portal(_router(seen)))
    out = service.handicap()
    assert out["handicap_index"] == 6.1
    post = [r for r in seen if r.method == "POST"][0]
    assert json.loads(post.content) == {"memberUID": "uid-1"}


def test_scores_sends_page_size(monkeypatch):
    seen: list[httpx.Request] = []
    monkeypatch.setattr(service, "_portal", lambda: _portal(_router(seen)))
    out = service.scores(limit=1)
    assert out["returned"] == 1
    post = [r for r in seen if r.url.path == pages.API_SCORES][0]
    body = json.loads(post.content)
    assert body["pageSize"] == 1
    assert body["includeCasualScores"] is False


def test_competitions_sends_full_parameter_set(monkeypatch):
    seen: list[httpx.Request] = []
    monkeypatch.setattr(service, "_portal", lambda: _portal(_router(seen)))
    out = service.competitions(limit=5)
    assert out["count"] == 0
    req = [r for r in seen if r.url.path == pages.API_COMPETITIONS][0]
    params = dict(req.url.params)
    for key in ("memberUid", "clubId", "competitionsPerPage", "sortKey", "memberCompetitionsOnly"):
        assert key in params
    assert params["memberUid"] == "uid-1"


def test_not_signed_in_fails_fast(monkeypatch):
    monkeypatch.setattr(
        service, "_portal", lambda: _portal(lambda req: httpx.Response(403, request=req))
    )
    with pytest.raises(NotSignedIn):
        service.profile()
