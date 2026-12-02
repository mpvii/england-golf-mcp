"""Signing in: drive a real browser, capture the session, leave the password alone.

The portal has no OAuth. Its only sign-in is an ASP.NET form asking for a WHS
membership number and a password, so the honest way to authenticate on someone's
behalf is *not* to hold their password — it is to open a browser, let them type
it, and keep only the resulting cookies.

This module is the only place that needs Playwright, and Playwright is an
optional dependency: reading tools work with just the stored cookies.
"""

from __future__ import annotations

import time
from datetime import UTC, datetime

from . import keychain, pages, shape
from .client import NotSignedIn, Portal, PortalError
from .keychain import StoredSession

DEFAULT_TIMEOUT = 300.0


class LoginError(RuntimeError):
    """Sign-in could not be started or did not complete."""


class LoginUnavailable(LoginError):
    """Playwright is not installed."""


def _utcnow() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _portal_cookies(cookies: list[dict]) -> list[dict]:
    return [c for c in cookies if "englandgolf" in (c.get("domain") or "")]


def _profile_hint(session: StoredSession) -> dict[str, str]:
    """Read name/number from the member API, best-effort, to label the session."""
    from . import pages, shape

    try:
        with Portal(session) as portal:
            me = portal.get_json(pages.API_SELF)
    except Exception:  # noqa: BLE001 - a hint is optional, never fail the login
        return {}
    hint: dict[str, str] = {}
    if shape.full_name(me):
        hint["name"] = str(shape.full_name(me))
    if me.get("MemberCode"):
        hint["membership_number"] = str(me["MemberCode"])
    return hint


def current_session() -> StoredSession:
    blob = keychain.load_blob()
    if not blob:
        raise LoginError("not signed in; run `england-golf-mcp login`")
    return StoredSession.from_blob(blob)


def status() -> dict:
    blob = keychain.load_blob()
    if not blob:
        return {"signed_in": False, "reason": "no session stored"}
    session = StoredSession.from_blob(blob)
    hint = session.membership_hint if isinstance(session.membership_hint, dict) else {}
    name = hint.get("name")
    number = hint.get("membership_number")
    signed_in = False
    with Portal(session) as portal:
        try:
            me = portal.get_json(pages.API_SELF)
            signed_in = True
        except (NotSignedIn, PortalError):
            me = {}
    if me:
        name = name or shape.full_name(me)
        number = number or me.get("MemberCode")
    return {
        "signed_in": signed_in,
        "saved_at": session.saved_at,
        "cookie_count": len(session.cookies),
        "name": name,
        "membership_number": number,
    }


def logout() -> bool:
    return keychain.delete_blob()


def login(*, timeout: float = DEFAULT_TIMEOUT, force: bool = False, headless: bool = False) -> dict:
    """Open the portal, wait for the user to sign in, and store the cookies.

    Returns the stored blob summary. Raises ``LoginError`` on timeout and
    ``LoginUnavailable`` when Playwright is missing.
    """
    if not force:
        blob = keychain.load_blob()
        if blob:
            session = StoredSession.from_blob(blob)
            with Portal(session) as portal:
                if portal.check():
                    return {"already_signed_in": True, **status()}

    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise LoginUnavailable(
            "login needs Playwright: pip install 'england-golf-mcp[login]' "
            "&& playwright install chromium"
        ) from exc

    hint: dict[str, str] = {}
    saved: dict | None = None

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=headless)
        context = browser.new_context()
        page = context.new_page()
        try:
            page.goto(pages.LOGIN, wait_until="domcontentloaded")
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline and not page.is_closed():
                # Only verify once the browser has left the login page; polling
                # the member area from a form still being filled in just gets
                # 403s and is needless traffic.
                on_login = any(
                    part in page.url for part in ("my-golf-login", "igolf-login")
                )
                cookies = _portal_cookies(context.cookies())
                if cookies and not on_login:
                    session = StoredSession(cookies=cookies)
                    with Portal(session) as portal:
                        if portal.check():
                            hint = _profile_hint(session)
                            saved = {
                                "cookies": cookies,
                                "saved_at": _utcnow(),
                                "membership_hint": hint,
                            }
                            break
                page.wait_for_timeout(1000)
        finally:
            context.close()
            browser.close()

    if saved is None:
        raise LoginError(
            f"no signed-in session after {int(timeout)}s; "
            "make sure the browser reached the member area"
        )

    keychain.save_blob(saved)
    return {
        "signed_in": True,
        "saved_at": saved["saved_at"],
        "cookie_count": len(saved["cookies"]),
        "name": hint.get("name"),
        "membership_number": hint.get("membership_number"),
    }
