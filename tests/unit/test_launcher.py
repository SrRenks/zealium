"""Launcher guards: Linux-only build and proxy spec parsing."""

from __future__ import annotations

import sys

import pytest

from zealium.browser import launcher
from zealium.browser.launcher import _ensure_supported_platform, _proxy_spec
from zealium.errors import Unsupported
from zealium.types import Identity, Profile, ProxySpec
from pathlib import Path


def _profile(identity: Identity) -> Profile:
    return Profile(name="test", root=Path("/tmp"), identity=identity)


def test_proxy_spec_accepts_strings_and_objects() -> None:
    assert _proxy_spec(_profile(Identity(proxy="socks5://127.0.0.1:1080"))) == ProxySpec(
        url="socks5://127.0.0.1:1080"
    )
    spec = ProxySpec(url="http://127.0.0.1:3128", username="u", password="p")
    assert _proxy_spec(_profile(Identity(proxy=spec))) is spec
    assert _proxy_spec(_profile(Identity())) is None


def test_platform_guard_rejects_non_linux(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.delenv("ZEALIUM_ALLOW_UNSUPPORTED_OS", raising=False)
    with pytest.raises(Unsupported):
        _ensure_supported_platform()


def test_platform_guard_can_be_overridden(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setenv("ZEALIUM_ALLOW_UNSUPPORTED_OS", "1")
    _ensure_supported_platform()


def test_platform_guard_allows_linux(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    _ensure_supported_platform()


def test_launcher_module_exposes_guard() -> None:
    assert launcher._ensure_supported_platform is _ensure_supported_platform
