from __future__ import annotations

import json
import subprocess

import pytest

from england_golf_mcp import keychain
from england_golf_mcp.keychain import StoredSession


def test_cookie_jar_skips_nameless_cookies():
    session = StoredSession(
        cookies=[
            {"name": "a", "value": "1"},
            {"value": "orphan"},
            {"name": "b", "value": "2"},
        ]
    )
    assert session.cookie_jar() == {"a": "1", "b": "2"}


def test_load_returns_none_when_item_missing(monkeypatch):
    monkeypatch.setattr(keychain, "supported", lambda: True)
    monkeypatch.setattr(
        keychain,
        "_run",
        lambda *a, **k: subprocess.CompletedProcess(
            a, 44, "", "The specified item could not be found"
        ),
    )
    assert keychain.load_blob() is None


def test_load_parses_stored_json(monkeypatch):
    blob = {"cookies": [{"name": "a", "value": "1"}], "saved_at": "2026-12-02T00:00:00+00:00"}
    monkeypatch.setattr(keychain, "supported", lambda: True)
    monkeypatch.setattr(
        keychain,
        "_run",
        lambda *a, **k: subprocess.CompletedProcess(a, 0, json.dumps(blob), ""),
    )
    assert keychain.load_blob() == blob


def test_refuses_on_non_macos(monkeypatch):
    monkeypatch.setattr(keychain, "supported", lambda: False)
    with pytest.raises(keychain.KeychainError):
        keychain.load_blob()
