#!/usr/bin/env python3
"""Enterprise bot-detection scenario matrix.

Visits public, account-free demo and detection pages, records vendor markers
from element attributes rather than prose, and writes redacted JSON. Captchas
are recorded, never solved; screenshots are hashed, not published.
"""

from __future__ import annotations

import asyncio
import hashlib
import ipaddress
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
    ("pixelscan", "https://pixelscan.net/bot-check"),
    ("fingerprintjs-oss", "https://fingerprintjs.github.io/fingerprintjs/"),
    ("fingerprintjs-demo", "https://demo.fingerprint.com/playground"),
    ("recaptcha-v3", "https://recaptcha-demo.appspot.com/recaptcha-v3-request-scores.php"),
    ("recaptcha-v2", "https://www.google.com/recaptcha/api2/demo"),
    ("hcaptcha", "https://accounts.hcaptcha.com/demo"),
    ("turnstile", "https://demo.turnstile.workers.dev/"),
    ("arkose", "https://demo.arkoselabs.com/"),
    ("browserleaks-tls", "https://browserleaks.com/tls"),
)
SETTLE_SECONDS = 4.0

MARKERS: dict[str, tuple[str, ...]] = {
    "cloudflare-turnstile": (r"challenges\.cloudflare\.com", r"cf-turnstile"),
    "recaptcha": (r"google\.com/recaptcha", r"gstatic\.com/recaptcha", r"g-recaptcha"),
    "hcaptcha": (r"hcaptcha\.com", r"h-captcha"),
    "datadome": (r"captcha-delivery\.com",),
    "kasada": (r"kpsdk",),
    "perimeterx-human": (r"px-captcha", r"perimeterx"),
    "arkose": (r"arkoselabs\.com", r"funcaptcha"),
    "fingerprintjs": (r"fingerprintjs", r"fpjs"),
    "browserleaks": (r"browserleaks",),
}
CHALLENGE_MARKERS = {
    "cloudflare-turnstile",
    "recaptcha",
    "hcaptcha",
    "datadome",
    "kasada",
    "perimeterx-human",
    "arkose",
}

_ATTRIBUTES = re.compile(r'(?:src|href|class|id)="([^"]*)"', re.IGNORECASE)
_IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_IPV6 = re.compile(r"\b(?:[0-9a-fA-F]{0,4}:){2,7}[0-9a-fA-F]{0,4}\b")


def detect_markers(html: str) -> list[str]:
    """Return vendor markers found in element attributes, not prose."""

    haystack = " ".join(_ATTRIBUTES.findall(html)).lower()
    return sorted(
        name
        for name, patterns in MARKERS.items()
        if any(re.search(pattern, haystack) for pattern in patterns)
    )


def _redact_match(match: re.Match[str]) -> str:
    token = match.group(0)
    try:
        ipaddress.ip_address(token)
    except ValueError:
        return token
    return "[redacted-ip]"


def redact(text: str) -> str:
    """Replace IP addresses and leave times and other colon text alone."""

    return _IPV6.sub(_redact_match, _IPV4.sub(_redact_match, text))


def _iframe_sources(sources: list[str]) -> list[str]:
    return [redact(str(source).split("?")[0])[:300] for source in sources[:20]]


def _outcome(record: dict) -> str:
    if record["error"]:
        return "error"
    if CHALLENGE_MARKERS.intersection(record["markers"]):
        return "challenge"
    title = str(record["title"]).lower()
    text = str(record["text"]).lower()
    blocked = ("access denied" in text or "attention required" in text
               or "just a moment" in title or "enable javascript and cookies" in text)
    return "blocked" if blocked else "loaded"


async def visit(engine, name: str, url: str, out: Path) -> dict:
    browser = await engine.open(engine.profile(f"enterprise-{name}"), headless=True)
    record: dict = {
        "target": name,
        "url": url,
        "title": None,
        "markers": [],
        "iframe_sources": [],
        "text": "",
        "outcome": "error",
        "screenshot": {"captured": False, "published": False},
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
            sources = await page.evaluate(
                "Array.from(document.querySelectorAll('iframe')).map((f) => f.src)"
            )
            record["iframe_sources"] = _iframe_sources(list(sources))
            record["text"] = redact(
                str(await page.evaluate("document.body ? document.body.innerText : ''"))
            )[:3000]
            png = await page.screenshot()
            record["screenshot"] = {
                "captured": True,
                "published": False,
                "sha256": hashlib.sha256(png).hexdigest(),
                "bytes": len(png),
            }
        except Exception as exc:
            record["error"] = f"{type(exc).__name__}: {exc}"[:500]
        record["outcome"] = _outcome(record)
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
        "markers_from": "element_attributes",
        "runs": records,
    }
    destination = out / f"{stamp:%Y-%m-%d}.json"
    destination.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(destination)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
