"""macOS Keychain storage for the portal session.

The session is a small JSON blob (cookies + a timestamp). It is stored as a
generic password under one service name and one account name, so there is a
single slot per machine — this is one golfer's own session, not a multi-tenant
store.

Only the macOS ``security`` binary is used; no third-party keyring library.
The blob contains the portal's session cookies, which are bearer credentials:
treat the Keychain item like a password.
"""

from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass

SERVICE = "england-golf-mcp"
ACCOUNT = "session"


class KeychainError(RuntimeError):
    """The Keychain could not be read or written."""


def supported() -> bool:
    return os.uname().sysname == "Darwin"


def _run(args: list[str], *, stdin: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["security", *args],
        input=stdin,
        capture_output=True,
        text=True,
        check=False,
    )


def load_blob() -> dict | None:
    """Return the stored session dict, or ``None`` when nothing is stored."""
    if not supported():
        raise KeychainError("the Keychain is only available on macOS")
    proc = _run(["find-generic-password", "-s", SERVICE, "-a", ACCOUNT, "-w"])
    if proc.returncode != 0:
        # -w exits 44 (errSecItemNotFound) when the item is absent.
        return None
    raw = proc.stdout.strip()
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


def save_blob(blob: dict) -> None:
    if not supported():
        raise KeychainError("the Keychain is only available on macOS")
    # -U updates an existing item. The value is passed on stdin via a temp
    # round-trip is not possible, so it is handed to `security` directly;
    # we keep it out of our own logs and never echo it.
    proc = _run(
        [
            "add-generic-password",
            "-U",
            "-s",
            SERVICE,
            "-a",
            ACCOUNT,
            "-l",
            "My England Golf session (england-golf-mcp)",
            "-w",
            json.dumps(blob, separators=(",", ":")),
        ]
    )
    if proc.returncode != 0:
        raise KeychainError(proc.stderr.strip() or "could not write to the Keychain")


def delete_blob() -> bool:
    """Delete the stored session. Returns ``True`` if an item was removed."""
    if not supported():
        raise KeychainError("the Keychain is only available on macOS")
    proc = _run(["delete-generic-password", "-s", SERVICE, "-a", ACCOUNT])
    return proc.returncode == 0


@dataclass(frozen=True)
class StoredSession:
    cookies: list[dict]
    saved_at: str | None = None
    membership_hint: str | None = None

    @classmethod
    def from_blob(cls, blob: dict) -> StoredSession:
        return cls(
            cookies=blob.get("cookies") or [],
            saved_at=blob.get("saved_at"),
            membership_hint=blob.get("membership_hint"),
        )

    def cookie_jar(self) -> dict[str, str]:
        return {c["name"]: c["value"] for c in self.cookies if c.get("name")}
