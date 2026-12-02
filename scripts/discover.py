#!/usr/bin/env python3
"""Save the portal's API responses so the shapers can be checked against reality.

Usage:
    uv run python scripts/discover.py [--out samples]

The files land in a git-ignored directory. They contain your own golf data.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from england_golf_mcp import pages  # noqa: E402
from england_golf_mcp.client import Portal  # noqa: E402
from england_golf_mcp.session import current_session  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="samples")
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()

    target = Path(args.out).expanduser()
    target.mkdir(parents=True, exist_ok=True)
    limit = max(1, args.limit)

    with Portal(current_session()) as portal:
        me = portal.get_json(pages.API_SELF)
        uid = me.get("MemberUid")
        responses = {
            "self": me,
            "handicap": portal.post_json(pages.API_HANDICAP, json={"memberUID": uid}),
            "scores": portal.post_json(
                pages.API_SCORES,
                json={
                    "pageNumber": 1,
                    "pageSize": limit,
                    "dateString": None,
                    "otherPassportId": None,
                    "includeCasualScores": True,
                },
            ),
            "competitions": portal.get_json(
                pages.API_COMPETITIONS,
                params={
                    "memberUid": uid,
                    "clubId": 0,
                    "competitionsPerPage": limit,
                    "pageNumber": 1,
                    "sortKey": "Date",
                    "sortAsc": False,
                    "fromDate": None,
                    "memberCompetitionsOnly": False,
                    "otherPassportId": None,
                },
            ),
        }

    for name, data in responses.items():
        path = target / f"{name}.json"
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        size = len(path.read_text(encoding="utf-8"))
        print(f"{name:14} {size:>7} bytes  {path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
