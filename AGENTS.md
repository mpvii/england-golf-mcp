# AGENTS.md — england-golf-mcp

An MCP server over the **My England Golf** member portal. There is no public API
for individuals, so this uses the portal's own internal JSON API with a session
the user creates by logging in.

## Rules

1. **Never take the password.** The portal's only login is an ASP.NET WebForms
   form. The server opens a real browser, the user types their credentials there,
   and we keep only the resulting cookies. Do not add a headless form-post path,
   do not store a password, do not log one.
2. **No secrets in the repo.** The session lives in the macOS Keychain (service
   `england-golf-mcp`, account `session`). `samples/` is git-ignored — it is the
   user's own golf data.
3. **Read-only, except the session.** `eg_login`/`eg_logout` touch only the
   Keychain item. No tool writes to England Golf.
4. **403 is "not signed in", not a bug.** The portal returns `401/403` without a
   live session. `client.py` maps that distinction; keep it. Do not add retries
   that mask it.
5. **Shape, don't dump.** `GetMyScores` returns ~40 fields per score, most of them
   internal flags. Tools return the small contract in `shape.py`, not the raw
   payload. When the portal adds a field, add it to a shaper deliberately.

## Verified portal facts

Base: `https://members.whsplatform.englandgolf.org`

Pages (HTML, only used by `discover`): `/my-profile` is the *account details
form*, not the handicap view. `/my-scores`, `/my-competitions`, `/my-stats`,
`/my-account`, `/my-friends` all `403` unauthenticated, `404` when unknown.
No OIDC: `/.well-known/openid-configuration` is `404`.

API (what the tools use):

| Endpoint | Method | Body / params |
| --- | --- | --- |
| `/api/Member/GetSelf` | GET | — |
| `/api/Score/GetMemberHandicapIndex` | POST | `{"memberUID": <MemberUid>}` (in the **body**; query gives 500) |
| `/api/Score/GetMyScores` | POST | `{"pageNumber":1,"pageSize":N,"dateString":null,"otherPassportId":null,"includeCasualScores":bool}` |
| `/api/competitions/GetMemberCompetitions` | GET | all of `memberUid, clubId, competitionsPerPage, pageNumber, sortKey, sortAsc, fromDate, memberCompetitionsOnly, otherPassportId` |

The competition endpoint returns 404 "No HTTP resource was found" when a
parameter is missing — that is action selection failing, not a missing route.

Login form fields: `ctl48$tbMembershipNumber`, `ctl48$tbPassword`,
`__VIEWSTATE`, `__EVENTVALIDATION`, postback on `ctl48$btnLogin`.

The ISV API (`isvapi.whsplatform.englandgolf.org`, Swagger at
`/swagger/v1/swagger.json`) is club-scoped and needs accreditation; it is
deliberately unused here.

## Layout

```
src/england_golf_mcp/pages.py     page URLs + API paths
src/england_golf_mcp/keychain.py  `security` wrapper, one session slot
src/england_golf_mcp/session.py   Playwright login, status, logout
src/england_golf_mcp/client.py    httpx + status semantics (403 -> NotSignedIn)
src/england_golf_mcp/shape.py     JSON -> tool dicts, date/number normalising
src/england_golf_mcp/service.py   one function per tool, calls the API
src/england_golf_mcp/server.py    MCPServer tools + argparse CLI
scripts/discover.py               dump API responses to samples/
```
