"""Probe parsing: browser facts become HostFacts."""

from __future__ import annotations

import pytest

from zealium.browser.probe import parse_probe
from zealium.errors import LaunchError

BASE = {
    "user_agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36"
    ),
    "chrome_major": 158,
    "platform": "Linux x86_64",
    "language": "en-US",
    "languages": ["en-US", "en"],
    "timezone": "America/Sao_Paulo",
    "webgl_vendor": "Google Inc.",
    "webgl_renderer": "ANGLE (Intel)",
    "headless_hint": False,
}


def test_linux_probe() -> None:
    facts = parse_probe(BASE)
    assert facts.os == "linux"
    assert facts.arch == "x86_64"
    assert facts.chrome_major == 158
    assert facts.timezone == "America/Sao_Paulo"
    assert facts.languages == ("en-US", "en")
    assert facts.headless is False
    assert facts.gpu_renderer == "ANGLE (Intel)"


def test_windows_probe() -> None:
    facts = parse_probe({**BASE, "platform": "Win32"})
    assert facts.os == "windows"


def test_macos_probe() -> None:
    facts = parse_probe({**BASE, "platform": "MacIntel"})
    assert facts.os == "macos"


def test_headless_is_detected_from_the_user_agent() -> None:
    user_agent = BASE["user_agent"].replace("Chrome/", "HeadlessChrome/")
    facts = parse_probe({**BASE, "user_agent": user_agent, "headless_hint": True})
    assert facts.headless is True


def test_arm64_user_agent() -> None:
    facts = parse_probe({**BASE, "user_agent": BASE["user_agent"].replace("x86_64", "aarch64")})
    assert facts.arch == "arm64"


def test_unknown_platform_is_refused() -> None:
    with pytest.raises(LaunchError):
        parse_probe({**BASE, "platform": "SunOS"})


def test_missing_chrome_major_is_refused() -> None:
    with pytest.raises(LaunchError):
        parse_probe({**BASE, "chrome_major": 0})
