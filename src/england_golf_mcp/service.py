"""Tool-friendly read functions: call the portal API, shape the JSON."""

from __future__ import annotations

from typing import Any

from . import pages, shape
from .client import Portal, PortalError
from .session import current_session


def _portal() -> Portal:
    """One connection per tool call; tests swap this for a mock transport."""
    return Portal(current_session())


def _self(portal: Portal) -> dict[str, Any]:
    return portal.get_json(pages.API_SELF)


def profile() -> dict[str, Any]:
    with _portal() as portal:
        return shape.shape_profile(_self(portal))


def handicap(*, include_explanation: bool = False) -> dict[str, Any]:
    with _portal() as portal:
        member_uid = _self(portal).get("MemberUid")
        if not member_uid:
            raise PortalError("the portal did not return a MemberUid")
        raw = portal.post_json(pages.API_HANDICAP, json={"memberUID": member_uid})
    return shape.shape_handicap(raw, include_explanation=include_explanation)


def scores(*, limit: int = 10, include_casual: bool = False) -> dict[str, Any]:
    body = {
        "pageNumber": 1,
        "pageSize": max(1, limit),
        "dateString": None,
        "otherPassportId": None,
        "includeCasualScores": include_casual,
    }
    with _portal() as portal:
        raw = portal.post_json(pages.API_SCORES, json=body)
    return shape.shape_scores(raw, limit=limit)


def competitions(*, limit: int = 10) -> dict[str, Any]:
    with _portal() as portal:
        member_uid = _self(portal).get("MemberUid")
        if not member_uid:
            raise PortalError("the portal did not return a MemberUid")
        # Every parameter must be present: the portal only selects the action
        # when the full set binds (otherwise it answers 404 "no resource").
        raw = portal.get_json(
            pages.API_COMPETITIONS,
            params={
                "memberUid": member_uid,
                "clubId": 0,
                "competitionsPerPage": max(1, limit),
                "pageNumber": 1,
                "sortKey": "Date",
                "sortAsc": False,
                "fromDate": None,
                "memberCompetitionsOnly": False,
                "otherPassportId": None,
            },
        )
    return shape.shape_competitions(raw, limit=limit)
