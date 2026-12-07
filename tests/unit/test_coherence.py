"""Coherence scoring from a synthetic fingerprint payload."""

from __future__ import annotations

from zealium.diagnostics.coherence import evaluate_coherence

GOOD = {
    "userAgent": "Mozilla/5.0",
    "webdriver": False,
    "renderer": "ANGLE (AMD, RADV PHOENIX)",
    "marker": None,
    "canvas": {"first": "abc", "second": "abc"},
    "webgl": {"renderer": "ANGLE (AMD, RADV PHOENIX)"},
    "fonts": {"present": ["Arial", "DejaVu Sans", "Ubuntu"], "metrics": {"Arial": 100, "serif": 101}},
    "audio": {"hash": "deadbeef", "sampleRate": 48000, "channels": 2},
    "codecs": {"h264": "probably", "vp9": "probably"},
    "screen": [1366, 768],
    "avail": [1366, 740],
    "languages": ["en-US", "en"],
    "language": "en-US",
    "timezone": "America/Sao_Paulo",
    "locale": "en-US",
    "dpr": 1,
    "hardwareConcurrency": 16,
    "main_world": {
        "userAgent": "Mozilla/5.0",
        "webdriver": False,
        "renderer": "ANGLE (AMD, RADV PHOENIX)",
        "marker": None,
        "timezone": "America/Sao_Paulo",
        "dpr": 1,
        "screen": [1366, 768],
        "hardwareConcurrency": 16,
    },
}


def test_clean_payload_passes() -> None:
    result = evaluate_coherence(GOOD)
    assert result["score"] == 1.0
    assert result["passed"] == result["total"]


def test_swiftshader_and_unstable_canvas_fail() -> None:
    payload = dict(GOOD)
    payload["canvas"] = {"first": "abc", "second": "def"}
    payload["webgl"] = {"renderer": "Google SwiftShader"}
    result = evaluate_coherence(payload)
    failed = {check["name"] for check in result["checks"] if not check["ok"]}
    assert failed == {"canvas_stable", "webgl_hardware"}
