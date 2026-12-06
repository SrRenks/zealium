#!/usr/bin/env python3
"""Enterprise bot-detection scenario matrix.

Visits public, account-free vendor demo and detection pages, records which
vendor markers are present and what the page shows, and writes redacted JSON.
It never solves a captcha; a challenge is recorded, not bypassed.
"""

from __future__ import annotations

import asyncio
import json
import os
import platform
import re
from datetime import datetime, timezone
from pathlib import Path

from zealium import Zealium

TARGETS = (
    ("creepjs", "https://abrahamjuliot.github.io/creepjs/"),
    ("rebrowser", "https://bot-detector.rebrowser.net/"),
    ("browserscan", "https://www.browserscan.net/bot-detection"),
    ("pixelscan", "https://pixelscan.net/"),
    ("fingerprintjs", "https://demo.fingerprint.com/"),
    ("recaptcha-demo", "https://www.google.com/recaptcha/api2/demo"),
    ("hcaptcha-demo", "https://accounts.hcaptcha.com/demo"),
    ("turnstile-demo", "https://turnstile-demo.cloudflareworkers.com/"),
    ("browserleaks-tls", "https://browserleaks.com/tls"),
)
SETTLE_SECONDS = 4.0

MARKERS: dict[str, tuple[str, ...]] = {
    "cloudflare-turnstile": ("cf-turnstile", "challenges.cloudflare.com", "turnstile"),
    "recaptcha": ("recaptcha/api.js", "g-recaptcha", "grecaptcha"),
    "hcaptcha": ("hcaptcha.com", "h-captcha", "hcaptcha"),
    "datadome": ("datadome", "captcha-delivery.com"),
    "akamai": ("akamai", "_abck", "bm_sz"),
    "kasada": ("kasada", "kpsdk"),
    "perimeterx-human": ("px-captcha", "_px", "perimeterx"),
    "arkose": ("arkoselabs", "funcaptcha", "arkose"),
    "fingerprintjs": ("fingerprintjs", "fpjs", "demo.fingerprint"),
    "browserleaks": ("browserleaks",),
}

_IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_IPV6 = re.compile(r"\b(?:[0-9a-fA-F]{0,4}:){2,7}[0-9a-fA-F]{0,4}\b")


def detect_markers(html: str) -> list[str]:
    """Return the vendor markers present in a page source."""

    lowered = html.lower()
    return sorted(
        name
        for name, needles in MARKERS.items()
        if any(needle in lowered for needle in needles)
    )


def redact(text: str) -> str:
    """Replace IP addresses with a placeholder."""

    return _IPV6.sub("[redacted-ip]", _IPV4.sub("[redacted-ip]", text))


async def visit(engine, name: str, url: str, out: Path) -> dict:
    browser = await engine.open(engine.profile(f"enterprise-{name}"), headless=True)
    record: dict = {
        "target": name,
        "url": url,
        "title": None,
        "markers": [],
        "iframe_sources": [],
        "text": "",
        "screenshot_withheld": True,
        "error": None,
    }
    try:
        page = await browser.new_page()
        try:
            await page.goto(url, wait="load", timeout=45)
            await asyncio.sleep(SETTLE_SECONDS)
            html = await page.content()
            record["title"] = redact(str(await page.title()))[:300]
            record["markers"] = detect_markers(str(html))
            record["iframe_sources"] = [
                redact(src)[:300]
                for src in await page.evaluate(
                    "Array.from(document.querySelectorAll('iframe')).map((f) => f.src).slice(0, 20)"
                )
            ]
            record["text"] = redact(str(await page.evaluate("document.body ? document.body.innerText : ''")))[:3000]
            await page.screenshot(str(out / f"{name}.png"))
        except Exception as exc:
            record["error"] = f"{type(exc).__name__}: {exc}"[:500]
        return record
    finally:
        await browser.close()


def main() -> int:
    executable = os.environ.get("ZEALIUM_CHROME")
    if not executable:
        print("ZEALIUM_CHROME is not set")
        return 1
    out = Path(__file__).resolve().parent / "enterprise"
    out.mkdir(parents=True, exist_ok=True)

    async def run() -> list[dict]:
        records: list[dict] = []
        async with Zealium(profiles_dir=out / "profiles", executable=executable) as engine:
            for name, url in TARGETS:
                records.append(await visit(engine, name, url, out))
        return records

    records = asyncio.run(run())
    stamp = datetime.now(timezone.utc)
    payload = {
        "date": stamp.isoformat(timespec="seconds"),
        "machine": platform.platform(),
        "chrome": executable,
        "residential_proxy": False,
        "captcha_solving": False,
        "runs": records,
    }
    destination = out / f"{stamp:%Y-%m-%d}.json"
    destination.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(destination)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
