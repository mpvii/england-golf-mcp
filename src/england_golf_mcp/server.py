"""MCP server and CLI.

Tools are read-only except ``eg_login``/``eg_logout``, which touch only this
machine's Keychain item — never the FPL/EG account itself. Signing in never
sends a password from this process: the browser window takes it.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from mcp.server import MCPServer

from . import pages, service, session
from .client import NotSignedIn, Portal, PortalError
from .session import LoginError, LoginUnavailable

mcp = MCPServer(
    "eg",
    instructions=(
        "Read-only access to the signed-in user's My England Golf (WHS) data: "
        "handicap index, recent scores and competition results. Call eg_status "
        "first. If it reports signed_in=false, tell the user to run "
        "`england-golf-mcp login` (or call eg_login) before asking for data."
    ),
)


def _guarded(fn, *args, **kwargs) -> dict[str, Any]:
    try:
        return fn(*args, **kwargs)
    except (NotSignedIn, LoginError, PortalError) as exc:
        return {"error": str(exc), "hint": "run `england-golf-mcp login` and try again"}


# --------------------------------------------------------------------------- #
# MCP tools
# --------------------------------------------------------------------------- #


@mcp.tool()
def eg_status() -> dict[str, Any]:
    """Whether the machine holds a live My England Golf session."""
    try:
        return session.status()
    except Exception as exc:  # noqa: BLE001 - status must never crash a client
        return {"signed_in": False, "error": str(exc)}


@mcp.tool()
def eg_login(force: bool = False, timeout_seconds: int = 300) -> dict[str, Any]:
    """Open a browser for the user to sign in; store only the session cookies.

    The user types their own WHS membership number and password in the window.
    Requires the optional ``login`` extra and a desktop session.
    """
    try:
        return session.login(timeout=float(timeout_seconds), force=force)
    except LoginUnavailable as exc:
        return {"error": str(exc)}
    except LoginError as exc:
        return {"error": str(exc)}


@mcp.tool()
def eg_logout() -> dict[str, Any]:
    """Remove the stored session from the Keychain."""
    return {"removed": session.logout()}


@mcp.tool()
def eg_profile() -> dict[str, Any]:
    """Name, membership number, home club and handicaps from the profile page."""
    return _guarded(service.profile)


@mcp.tool()
def eg_handicap(include_explanation: bool = False) -> dict[str, Any]:
    """Current Handicap Index and Low Index.

    ``include_explanation`` adds the portal's calculation breakdown (how many
    scores counted, soft/hard cap notes), which is long and usually not needed.
    """
    return _guarded(service.handicap, include_explanation=include_explanation)


@mcp.tool()
def eg_scores(limit: int = 10, include_casual: bool = False) -> dict[str, Any]:
    """Score history: date, course, tee, gross, score differential, points.

    ``include_casual`` includes casual/general-play rounds, which the portal
    hides from the handicap history view by default.
    """
    return _guarded(service.scores, limit=limit, include_casual=include_casual)


@mcp.tool()
def eg_competitions(limit: int = 10) -> dict[str, Any]:
    """Recent competition results: date, competition, position and score."""
    return _guarded(service.competitions, limit=limit)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


def _print(data: Any) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def _discover(out_dir: str) -> None:
    """Save the raw member pages so parsers can be tuned against real markup."""
    from pathlib import Path

    target = Path(out_dir).expanduser()
    target.mkdir(parents=True, exist_ok=True)
    with Portal(session.current_session()) as portal:
        for name, url in pages.ALL_PAGES.items():
            try:
                html = portal.get_html(url)
            except Exception as exc:  # noqa: BLE001 - keep going, report per page
                print(f"{name}: {exc}", file=sys.stderr)
                continue
            (target / f"{name}.html").write_text(html, encoding="utf-8")
            print(f"{name}: {len(html)} chars -> {target / f'{name}.html'}", file=sys.stderr)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="england-golf-mcp")
    sub = parser.add_subparsers(dest="command")

    p_login = sub.add_parser("login", help="sign in through a browser window")
    p_login.add_argument("--timeout", type=int, default=int(session.DEFAULT_TIMEOUT))
    p_login.add_argument("--force", action="store_true", help="sign in even if a session works")
    p_login.add_argument("--headless", action="store_true")

    sub.add_parser("status", help="show whether a live session is stored")
    sub.add_parser("logout", help="remove the stored session")

    p_discover = sub.add_parser("discover", help="save member pages as HTML for parser tuning")
    p_discover.add_argument("--out", default="samples")

    sub.add_parser("serve", help="run the MCP server on stdio (default)")

    args = parser.parse_args(argv)

    if args.command in (None, "serve"):
        mcp.run(transport="stdio")
        return

    if args.command == "login":
        try:
            _print(
                session.login(
                    timeout=float(args.timeout), force=args.force, headless=args.headless
                )
            )
        except LoginUnavailable as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(1) from exc
        except LoginError as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(1) from exc
        return

    if args.command == "status":
        _print(session.status())
        return

    if args.command == "logout":
        _print({"removed": session.logout()})
        return

    if args.command == "discover":
        try:
            _discover(args.out)
        except (NotSignedIn, LoginError) as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(1) from exc
        return


if __name__ == "__main__":
    main()
