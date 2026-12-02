"""Shape the portal's JSON into small, stable dictionaries.

The portal's payloads are wide (a single score carries ~40 fields, most of them
internal flags). Tools should not hand all of that to a model, so each shaper
picks the fields that answer the question and normalises dates and numbers.
Field names here are the tool contract; the portal's names are only used on the
right-hand side.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any


def _iso_date(value: Any) -> str | None:
    """Portal dates arrive as ``dd/mm/yyyy`` or ISO; return ISO ``yyyy-mm-dd``."""
    if not value:
        return None
    text = str(value)
    for fmt in ("%d/%m/%Y", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    return text


def _num(value: Any) -> int | float | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return int(number) if number.is_integer() else number


def full_name(raw: dict[str, Any]) -> str | None:
    parts = [raw.get("FirstName"), raw.get("LastName")]
    name = " ".join(p for p in parts if p)
    return name or None


def shape_profile(raw: dict[str, Any]) -> dict[str, Any]:
    club = raw.get("HomeClub") or {}
    return {
        "name": full_name(raw),
        "first_name": raw.get("FirstName"),
        "last_name": raw.get("LastName"),
        "member_code": raw.get("MemberCode"),
        "member_uid": raw.get("MemberUid"),
        "passport_id": raw.get("PassportId"),
        "home_club": club.get("ClubName"),
        "region": raw.get("Region"),
        "country": raw.get("Country"),
        "member_type": raw.get("MemberType"),
        "email": raw.get("Email"),
        "photo": raw.get("ProfilePhotoPath"),
        "percentile": {
            "club": raw.get("TopPercentClub"),
            "region": raw.get("TopPercentRegion"),
            "country": raw.get("TopPercentCountry"),
        },
    }


def shape_handicap(raw: dict[str, Any], *, include_explanation: bool = False) -> dict[str, Any]:
    detail = raw.get("ExplanationDetail") or {}
    result: dict[str, Any] = {
        "handicap_index": _num(raw.get("HandicapIndexText")),
        "low_index": _num(raw.get("LowHandicapIndexText")),
        "as_at": raw.get("AsAtText"),
        "last_score_date": _iso_date(raw.get("LastScorePlayDate")),
        "scores_counted": detail.get("scoreCount"),
        "scores_used": detail.get("scoresToBeUsed"),
        "unrounded_index": detail.get("unroundedUncappedHandicapIndex"),
        "is_withdrawn": detail.get("isWithdrawn"),
        "is_frozen": detail.get("isFrozen"),
    }
    if raw.get("ErrorMessage"):
        result["error"] = raw["ErrorMessage"]
    if include_explanation and raw.get("Explanation"):
        result["explanation"] = raw["Explanation"]
    return result


def shape_score(score: dict[str, Any]) -> dict[str, Any]:
    return {
        "play_date": _iso_date(score.get("PlayDate")),
        "course": score.get("CourseName"),
        "tee": score.get("Marker"),
        "gross": _num(score.get("AdjustedGross")),
        "differential": _num(score.get("HCDiff")),
        "handicap_index_at_time": _num(score.get("HandicapIndex")),
        "course_handicap": _num(score.get("CourseHandicap")),
        "stableford_points": _num(score.get("StablefordPoints")),
        "counted_in_handicap": score.get("CountedInHandicap"),
        "is_competition": score.get("IsCompetitionScore"),
        "is_nine_hole": score.get("IsNineHole"),
        "slope": _num(score.get("Slope")),
        "course_rating": _num(score.get("CourseRating")),
        "score_uid": score.get("ScoreUID"),
    }


def shape_scores(raw: dict[str, Any], *, limit: int = 10) -> dict[str, Any]:
    scores = [shape_score(s) for s in (raw.get("Scores") or [])][: max(1, limit)]
    return {
        "total_count": raw.get("TotalCount"),
        "returned": len(scores),
        "scores": scores,
    }


def shape_competition(entry: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": entry.get("Name"),
        "club": entry.get("ClubName"),
        "date": _iso_date(entry.get("RoundDate")),
        "gender": entry.get("Gender"),
        "round": entry.get("RoundName") or entry.get("RoundNo"),
        "holes": 9 if entry.get("NineHole") else 18,
        "competition_id": entry.get("CompetitionId"),
        "is_matchplay": entry.get("IsMatchplay"),
    }


def shape_competitions(rows: list[dict[str, Any]] | None, *, limit: int = 10) -> dict[str, Any]:
    items = [shape_competition(e) for e in (rows or [])][: max(1, limit)]
    return {"count": len(items), "competitions": items}
