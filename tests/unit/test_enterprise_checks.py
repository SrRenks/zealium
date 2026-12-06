"""Scenario scoring from a synthetic signal payload."""

from __future__ import annotations

from zealium.diagnostics.enterprise import evaluate_checks

GOOD = {
    "webdriver": False,
    "chrome": "object",
    "plugins": 3,
    "headlessUA": False,
    "driverGlobals": [],
    "renderer": "Mesa Intel(R) UHD",
    "webrtc": 0,
    "languages": ["en-US"],
    "language": "en-US",
    "timezone": "America/Sao_Paulo",
    "locale": "en-US",
    "dpr": 1,
    "hardwareConcurrency": 8,
    "anyPointer": [True, False, False],
    "screen": [1366, 768],
    "avail": [1366, 740],
}


def test_all_checks_pass_on_a_clean_payload() -> None:
    result = evaluate_checks(GOOD)
    assert result["score"] == 1.0
    assert result["passed"] == result["total"]


def test_headless_markers_are_reported() -> None:
    payload = dict(GOOD, headlessUA=True, webdriver=True, driverGlobals=["webdriver"], webrtc=2)
    result = evaluate_checks(payload)
    failed = {check["name"] for check in result["checks"] if not check["ok"]}
    assert failed == {"headless_ua", "webdriver", "automation_globals", "webrtc_candidates"}


def test_swiftshader_fails_the_renderer_check() -> None:
    payload = dict(GOOD, renderer="Google SwiftShader")
    result = evaluate_checks(payload)
    failed = {check["name"] for check in result["checks"] if not check["ok"]}
    assert failed == {"webgl_renderer"}
