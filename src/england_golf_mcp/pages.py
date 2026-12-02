"""URLs on the My England Golf member portal.

Two kinds live here:

* **Pages** — the signed-in HTML routes. Unauthenticated requests to a real page
  return ``403``; unknown slugs return ``404``. ``/my-profile`` is the *account
  details* form, not the handicap view, so pages are only used by ``discover``.
* **API** — the portal's own JSON endpoints, found in the Vue/axios services
  under ``/controls-vue/services/`` and ``/controls/*/viewmodel.js``. These are
  what the tools use.

The ``Template.aspx?page=...`` form still works: it 301-redirects to the slug.
"""

from __future__ import annotations

BASE = "https://members.whsplatform.englandgolf.org"

# --- pages ------------------------------------------------------------------ #
LOGIN = f"{BASE}/my-golf-login"
LOGIN_IGOLF = f"{BASE}/igolf-login"

PROFILE = f"{BASE}/my-profile"
ACCOUNT = f"{BASE}/my-account"
SCORES = f"{BASE}/my-scores"
COMPETITIONS = f"{BASE}/my-competitions"
STATS = f"{BASE}/my-stats"
FRIENDS = f"{BASE}/my-friends"

ALL_PAGES: dict[str, str] = {
    "profile": PROFILE,
    "account": ACCOUNT,
    "scores": SCORES,
    "competitions": COMPETITIONS,
    "stats": STATS,
    "friends": FRIENDS,
}

# --- JSON API --------------------------------------------------------------- #
# The member's own record: name, home club, ids. GET.
API_SELF = "/api/Member/GetSelf"
# Current Handicap Index + Low Index + the calculation breakdown. POST body
# {"memberUID": "<MemberUid from API_SELF>"}.
API_HANDICAP = "/api/Score/GetMemberHandicapIndex"
# Score history, newest first. POST body {pageNumber, pageSize, dateString,
# otherPassportId, includeCasualScores}.
API_SCORES = "/api/Score/GetMyScores"
# Competitions played, newest first. GET with the full parameter set (an action
# is only selected when every parameter is present).
API_COMPETITIONS = "/api/competitions/GetMemberCompetitions"
