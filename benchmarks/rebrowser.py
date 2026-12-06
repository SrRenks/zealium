#!/usr/bin/env python3
"""Trigger the rebrowser bot-detector's interaction-dependent tests.

The public page asks the visitor to call several functions so its checks can
run. This script does exactly that, records the pass/fail table before and
after, and writes redacted JSON. It does not attempt to defeat a challenge.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import platform
from datetime import datetime, timezone
from pathlib import Path

from zealium import Zealium
from zealium.detection import redact

URL = "https://bot-detector.rebrowser.net/"
SETTLE = 3.0

TRIGGER = r"""
(async () => {
  const called = [];
  for (const name of ['dummyFn', 'exposedFn']) {
    try {
      if (typeof window[name] === 'function') {
        window[name]();
        called.push(name);
      }
    } catch (error) {
      called.push(name + ':error');
    }
  }
  try {
    document.getElementsByClassName('div');
    called.push('mainWorldExecution');
  } catch (error) {
    called.push('mainWorldExecution:error');
  }
  try {
    document.getElementById('detections-json');
    called.push('sourceUrlLeak');
  } catch (error) {
    called.push('sourceUrlLeak:error');
  }
  return called;
})()
"""

ROWS = r"""
Array.from(document.querySelectorAll('tr')).map((row) => row.innerText)
"""


def parse_rows(rows: list[str]) -> list[dict]:
    parsed = []
    for row in rows:
        parts = [part.strip() for part in str(row).split("\t")]
        if len(parts) >= 2 and parts[0] and not parts[0].lower().startswith("test name"):
            parsed.append(
                {
                    "test": parts[0],
                    "time": parts[1] if len(parts) > 1 else "",
                    "notes": parts[2] if len(parts) > 2 else "",
                }
            )
    return parsed


async def main() -> int:
    executable = os.environ.get("ZEALIUM_CHROME")
    if not executable:
        print("ZEALIUM_CHROME is not set")
        return 1
    out = Path(__file__).resolve().parent / "rebrowser"
    out.mkdir(parents=True, exist_ok=True)
    async with Zealium(profiles_dir=out / "profiles", executable=executable) as engine:
        browser = await engine.open(engine.profile("rebrowser"), headless=True)
        record: dict = {"url": URL, "before": [], "after": [], "called": [], "error": None}
        try:
            page = await browser.new_page()
            try:
                await page.goto(URL, wait="load", timeout=45)
                await asyncio.sleep(SETTLE)
                record["before"] = parse_rows(list(await page.evaluate(ROWS)))
                record["called"] = list(await page.evaluate(TRIGGER))
                await asyncio.sleep(2.0)
                record["after"] = parse_rows(list(await page.evaluate(ROWS)))
                png = await page.screenshot()
                record["screenshot"] = {
                    "captured": True,
                    "published": False,
                    "sha256": hashlib.sha256(png).hexdigest(),
                }
            except Exception as exc:
                record["error"] = f"{type(exc).__name__}: {exc}"[:500]
        finally:
            await browser.close()
    stamp = datetime.now(timezone.utc)
    payload = {
        "date": stamp.isoformat(timespec="seconds"),
        "machine": platform.platform(),
        "captcha_solving": False,
        "runs": [record],
    }
    payload = json.loads(redact(json.dumps(payload)))
    destination = out / f"{stamp:%Y-%m-%d}.json"
    destination.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(destination)
    for row in record["after"]:
        print(f"{row['test']:24} {row['notes'][:80]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
