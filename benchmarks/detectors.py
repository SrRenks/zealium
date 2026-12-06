#!/usr/bin/env python3
"""Indicative detector survey on public pages.

The engine visits three public detector pages, captures a screenshot and the
visible text, and writes one JSON record per run. It is not a vendor score: the
machine has no residential exit, and every result is headless-tier.
"""

from __future__ import annotations

import asyncio
import json
import os
import platform
from datetime import datetime, timezone
from pathlib import Path

from zealium import Zealium

TARGETS = (
    ("creepjs", "https://abrahamjuliot.github.io/creepjs/"),
    ("rebrowser", "https://bot-detector.rebrowser.net/"),
    ("browserleaks-js", "https://browserleaks.com/javascript"),
    ("browserleaks-webrtc", "https://browserleaks.com/webrtc"),
)
SETTLE_SECONDS = 5.0


async def capture(engine, name: str, url: str, tier: str, out: Path) -> dict:
    browser = await engine.open(
        engine.profile(f"detector-{name}-{tier}"),
        headless=tier == "headless",
    )
    record = {
        "target": name,
        "tier": tier,
        "url": url,
        "title": None,
        "text": "",
        "screenshot": None,
        "error": None,
    }
    try:
        page = await browser.new_page()
        try:
            await page.goto(url, wait="load", timeout=45)
            await asyncio.sleep(SETTLE_SECONDS)
            record["title"] = await page.title()
            text = await page.evaluate("document.body ? document.body.innerText : ''")
            record["text"] = str(text)[:4000]
            shot = out / f"{name}-{tier}.png"
            await page.screenshot(str(shot))
            record["screenshot"] = shot.name
        except Exception as exc:
            record["error"] = f"{type(exc).__name__}: {exc}"
        return record
    finally:
        await browser.close()


def main() -> int:
    executable = os.environ.get("ZEALIUM_CHROME")
    if not executable:
        print("ZEALIUM_CHROME is not set")
        return 1
    out = Path(__file__).resolve().parent / "detectors"
    out.mkdir(parents=True, exist_ok=True)

    async def run() -> list[dict]:
        records: list[dict] = []
        async with Zealium(profiles_dir=out / "profiles", executable=executable) as engine:
            for name, url in TARGETS:
                records.append(await capture(engine, name, url, "headless", out))
            if os.environ.get("ZEALIUM_HEADFUL") == "1" and os.environ.get("DISPLAY"):
                for name, url in TARGETS:
                    records.append(await capture(engine, name, url, "headful", out))
        return records

    records = asyncio.run(run())
    stamp = datetime.now(timezone.utc)
    payload = {
        "date": stamp.isoformat(timespec="seconds"),
        "machine": platform.platform(),
        "chrome": executable,
        "residential_proxy": False,
        "runs": records,
    }
    destination = out / f"{stamp:%Y-%m-%d}.json"
    destination.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(destination)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
