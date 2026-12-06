"""Doctor: compare what the page sees with what the engine claims.

The report is evidence, not a scoreboard. A check fails when the browser and the
identity tell different stories, or when an automation artifact is visible.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..identity.facts import HostFacts
from ..types import Identity
from .checks import read_signals
from .site import DoctorSite

_HEADFUL_SKIP = {"focus"}


@dataclass(frozen=True, slots=True)
class Check:
    name: str
    passed: bool
    detail: str


@dataclass(frozen=True, slots=True)
class DoctorReport:
    url: str
    headless: bool
    checks: tuple[Check, ...]

    @property
    def passed(self) -> int:
        return sum(1 for check in self.checks if check.passed)

    @property
    def failed(self) -> tuple[Check, ...]:
        return tuple(check for check in self.checks if not check.passed)

    @property
    def score(self) -> float:
        if not self.checks:
            return 0.0
        return round(100.0 * self.passed / len(self.checks), 1)

    def to_dict(self) -> dict[str, Any]:
        return {
            "url": self.url,
            "headless": self.headless,
            "score": self.score,
            "passed": self.passed,
            "total": len(self.checks),
            "checks": [
                {"name": check.name, "passed": check.passed, "detail": check.detail}
                for check in self.checks
            ],
        }


async def run_doctor(browser: Any) -> DoctorReport:
    """Open a blank page, read the signals, and build the report."""

    headless = browser.capabilities.headful is False
    site = await DoctorSite().start()
    page = await browser.new_page()
    try:
        await page.goto(site.url, wait="load")
        signals = await read_signals(page)
    finally:
        await page.close(ignore=True)
        await site.close()
    checks = evaluate_signals(
        signals,
        host=browser.host,
        identity=browser.identity,
        headless=headless,
    )
    return DoctorReport(url=site.url, headless=headless, checks=checks)


def evaluate_signals(
    signals: dict[str, Any],
    *,
    host: HostFacts,
    identity: Identity,
    headless: bool,
) -> tuple[Check, ...]:
    """Turn raw page signals into pass and fail checks."""

    results: list[Check] = []

    def add(name: str, passed: bool, detail: str) -> None:
        results.append(Check(name=name, passed=bool(passed), detail=detail))

    add("webdriver", signals.get("webdriver") is False, "navigator.webdriver must not be true")
    add(
        "engine-globals",
        not signals.get("engine_globals"),
        f"engine globals: {signals.get('engine_globals')}",
    )
    add("chrome-object", bool(signals.get("chrome_object")), "window.chrome must exist")
    add("chrome-keys", bool(signals.get("chrome_keys")), "window.chrome must not be empty")
    add(
        "plugins",
        bool(signals.get("plugins_length")) and bool(signals.get("plugins_named")),
        f"plugins length {signals.get('plugins_length')}",
    )
    add("languages", _languages_match(signals, identity), "navigator.languages must follow the locale")
    add("timezone", _timezone_matches(signals, host, identity), "timezone must equal the resolved identity")
    add("canvas-stable", bool(signals.get("canvas_stable")), "two canvas reads must hash the same")
    if not headless:
        add("webgl", bool(signals.get("webgl_renderer")), "WebGL renderer must be readable")
    add("screen", _screen_coherent(signals), "window must fit inside the screen")
    add("dpr", float(signals.get("dpr") or 0) > 0, "devicePixelRatio must be positive")
    add("platform", _platform_matches(signals, host), "platform must match the host OS")
    add("tier", _tier_matches(signals, headless), "headful must not advertise a headless hint")
    add("brands", _brands_present(signals), "User-Agent brands must be present")
    add("permissions", bool(signals.get("permissions_api")), "permissions.query must exist")
    add("media", bool(signals.get("media_devices")), "enumerateDevices must exist")
    add("pdf", signals.get("pdf_viewer") is True, "pdfViewerEnabled must be true on Chrome")
    add("cores", int(signals.get("hardware_concurrency") or 0) >= 1, "hardwareConcurrency must be positive")
    add("notification", signals.get("notification_permission") in (None, "granted", "denied", "default"), "permission state must be valid")

    if not headless:
        add("focus", bool(signals.get("focus")), "a headful page must have focus")
    return tuple(results)


def _languages_match(signals: dict[str, Any], identity: Identity) -> bool:
    if not identity.locale:
        return True
    languages = [str(item) for item in signals.get("languages") or []]
    if not languages:
        return False
    return languages[0].split("-")[0].lower() == identity.locale.split("-")[0].lower()


def _timezone_matches(signals: dict[str, Any], host: HostFacts, identity: Identity) -> bool:
    expected = identity.timezone or host.timezone
    return str(signals.get("timezone")) == expected


def _screen_coherent(signals: dict[str, Any]) -> bool:
    screen = signals.get("screen") or [0, 0]
    window = signals.get("window") or [0, 0, 0, 0]
    if len(screen) < 2 or len(window) < 4:
        return False
    width = int(window[0])
    height = int(window[1])
    inner_width = int(window[2])
    inner_height = int(window[3])
    return (
        int(screen[0]) >= width >= inner_width > 0
        and int(screen[1]) >= height >= inner_height > 0
    )


def _platform_matches(signals: dict[str, Any], host: HostFacts) -> bool:
    platform = str(signals.get("platform") or "")
    if host.os == "windows":
        return platform.startswith("Win")
    if host.os == "macos":
        return platform == "MacIntel"
    if host.os == "linux":
        return platform.startswith("Linux")
    return False


def _tier_matches(signals: dict[str, Any], headless: bool) -> bool:
    if headless:
        return True
    return not bool(signals.get("headless_hint"))


def _brands_present(signals: dict[str, Any]) -> bool:
    brands = signals.get("brands") or []
    return any(brand in brands for brand in ("Chromium", "Google Chrome"))
