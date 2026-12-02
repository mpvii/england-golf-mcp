from __future__ import annotations

from england_golf_mcp import shape

SELF = {
    "FirstName": "Alex",
    "LastName": "Golfer",
    "MemberCode": 1234567,
    "MemberUid": "00000000-0000-0000-0000-000000000000",
    "PassportId": 123456,
    "Email": "alex@example.com",
    "Region": "Example Region",
    "Country": "England",
    "MemberType": "18 Hole Membership",
    "TopPercentClub": "10%",
    "ProfilePhotoPath": "https://example.com/photo.jpg",
    "HomeClub": {"ClubName": "Example Golf Club"},
}

HANDICAP = {
    "HandicapIndexText": "6.1",
    "LowHandicapIndexText": "2.9",
    "AsAtText": "Today",
    "LastScorePlayDate": "2026-11-15T00:00:00",
    "Explanation": "long breakdown",
    "ExplanationDetail": {
        "scoreCount": 20,
        "scoresToBeUsed": 8,
        "unroundedUncappedHandicapIndex": 6.275,
        "isWithdrawn": False,
        "isFrozen": False,
    },
}

SCORES = {
    "TotalCount": 2,
    "Scores": [
        {
            "PlayDate": "15/11/2026",
            "CourseName": "Example Golf Club",
            "Marker": "White",
            "AdjustedGross": 72,
            "HCDiff": "5.3",
            "HandicapIndex": "6.2",
            "CourseHandicap": "4",
            "StablefordPoints": 37,
            "CountedInHandicap": True,
            "IsCompetitionScore": False,
            "IsNineHole": False,
            "Slope": 110,
            "CourseRating": "66.8",
            "ScoreUID": "score-1",
        },
        {
            "PlayDate": "11/10/2026",
            "CourseName": "Example Golf Club",
            "Marker": "Yellow",
            "AdjustedGross": 77,
            "HCDiff": "8.1",
            "CourseHandicap": "6",
            "StablefordPoints": 34,
            "CountedInHandicap": True,
            "IsCompetitionScore": True,
            "IsNineHole": False,
            "ScoreUID": "score-2",
        },
    ],
}

COMPETITIONS = [
    {
        "Name": "Club Medal",
        "ClubName": "Example Golf Club",
        "RoundDate": "2026-10-12T00:00:00",
        "Gender": "X",
        "RoundName": None,
        "RoundNo": 1,
        "NineHole": False,
        "CompetitionId": 42,
        "IsMatchplay": False,
    }
]


def test_profile_shapes_and_drops_noise():
    out = shape.shape_profile(SELF)
    assert out["name"] == "Alex Golfer"
    assert out["home_club"] == "Example Golf Club"
    assert out["percentile"]["club"] == "10%"
    assert "NoEmailOnRecord" not in out


def test_handicap_numbers_and_optional_explanation():
    out = shape.shape_handicap(HANDICAP)
    assert out["handicap_index"] == 6.1
    assert out["low_index"] == 2.9
    assert out["last_score_date"] == "2026-11-15"
    assert out["scores_used"] == 8
    assert "explanation" not in out

    with_explanation = shape.shape_handicap(HANDICAP, include_explanation=True)
    assert with_explanation["explanation"] == "long breakdown"


def test_scores_are_dated_iso_and_limited():
    out = shape.shape_scores(SCORES, limit=2)
    assert out["total_count"] == 2
    assert out["returned"] == 2
    first = out["scores"][0]
    assert first["play_date"] == "2026-11-15"
    assert first["gross"] == 72
    assert first["differential"] == 5.3
    assert first["course_handicap"] == 4
    assert first["is_competition"] is False
    assert out["scores"][1]["is_competition"] is True


def test_scores_respect_limit():
    assert shape.shape_scores(SCORES, limit=1)["returned"] == 1


def test_competitions_shape():
    out = shape.shape_competitions(COMPETITIONS)
    first = out["competitions"][0]
    assert out["count"] == 1
    assert first["name"] == "Club Medal"
    assert first["date"] == "2026-10-12"
    assert first["holes"] == 18
    assert first["round"] == 1
    assert shape.shape_competitions(None)["count"] == 0


def test_num_tolerates_blank_and_text():
    assert shape._num("") is None
    assert shape._num("n/a") is None
    assert shape._num("4") == 4
    assert shape._num("6.2") == 6.2
