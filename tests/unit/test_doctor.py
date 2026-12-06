"""Doctor scoring from fabricated signals."""

from __future__ import annotations

from zealium.diagnostics import evaluate_signals
from zealium.identity.facts import HostFacts
from zealium.types import Identity

HOST = HostFacts(
    os="linux",
    arch="x86_64",
    chrome_major=158,
    timezone="UTC",
    locale="en-US",
    languages=("en-US", "en"),
)
IDENTITY = Identity(locale="en-US", timezone="UTC")


def _signals(**overrides):
    base = {
        "webdriver": False,
        "engine_globals": [],
        "chrome_object": True,
        "chrome_keys": ["loadTimes"],
        "plugins_length": 5,
        "plugins_named": True,
        "languages": ["en-US", "en"],
        "language": "en-US",
        "platform": "Linux x86_64",
        "timezone": "UTC",
        "hardware_concurrency": 8,
        "screen": [1920, 1080],
        "window": [1280, 800, 1265, 700],
        "dpr": 1,
        "webgl_renderer": "ANGLE",
        "canvas_stable": True,
        "focus": True,
        "notification_permission": "default",
        "permissions_api": True,
        "media_devices": True,
        "brands": ["Chromium", "Google Chrome"],
        "pdf_viewer": True,
        "headless_hint": False,
    }
    base.update(overrides)
    return base


def test_headful_signals_all_pass() -> None:
    checks = evaluate_signals(_signals(), host=HOST, identity=IDENTITY, headless=False)
    assert len(checks) == 20
    assert all(check.passed for check in checks)


def test_headless_skips_gpu_and_focus_checks() -> None:
    checks = evaluate_signals(
        _signals(headless_hint=True, webgl_renderer=None, focus=False),
        host=HOST,
        identity=IDENTITY,
        headless=True,
    )
    names = {check.name for check in checks}
    assert len(checks) == 18
    assert "webgl" not in names
    assert "focus" not in names
    assert all(check.passed for check in checks)


def test_headless_accepts_a_hidden_user_agent() -> None:
    checks = evaluate_signals(
        _signals(headless_hint=False), host=HOST, identity=IDENTITY, headless=True
    )
    assert all(check.passed for check in checks)


def test_headful_rejects_a_headless_hint() -> None:
    checks = evaluate_signals(
        _signals(headless_hint=True), host=HOST, identity=IDENTITY, headless=False
    )
    failed = [check.name for check in checks if not check.passed]
    assert "tier" in failed


def test_webdriver_is_reported() -> None:
    checks = evaluate_signals(_signals(webdriver=True), host=HOST, identity=IDENTITY, headless=False)
    failed = [check.name for check in checks if not check.passed]
    assert failed == ["webdriver"]


def test_engine_globals_are_reported() -> None:
    checks = evaluate_signals(
        _signals(engine_globals=["__playwright"]),
        host=HOST,
        identity=IDENTITY,
        headless=False,
    )
    failed = [check.name for check in checks if not check.passed]
    assert "engine-globals" in failed
