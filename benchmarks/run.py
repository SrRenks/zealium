#!/usr/bin/env python3
"""Indicative benchmark: doctor stability and timing on this machine.

This is not a market proof. It measures one host, stock Chrome and the engine,
with no residential proxy. Competitor runs are a later addition.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import platform
import time
from datetime import datetime, timezone
from pathlib import Path

from zealium import Zealium
from zealium.diagnostics import run_doctor

RUNS = 3


async def measure(executable: str, profiles: Path, headless: bool) -> list[dict]:
    rows = []
    async with Zealium(profiles_dir=profiles, executable=executable) as engine:
        for index in range(RUNS):
            started = time.perf_counter()
            browser = await engine.open(
                engine.profile(f"bench-{int(headless)}-{index}"),
                headless=headless,
            )
            try:
                report = await run_doctor(browser)
            finally:
                await browser.close()
            rows.append(
                {
                    "headless": headless,
                    "score": report.score,
                    "passed": report.passed,
                    "total": len(report.checks),
                    "seconds": round(time.perf_counter() - started, 2),
                }
            )
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--headful", action="store_true", help="also measure a real display")
    arguments = parser.parse_args()
    executable = os.environ.get("ZEALIUM_CHROME")
    if not executable:
        print("ZEALIUM_CHROME is not set")
        return 1
    root = Path(__file__).resolve().parent
    rows: list[dict] = []
    tiers = [True, False] if arguments.headful else [True]
    for headless in tiers:
        if not headless and not os.environ.get("DISPLAY"):
            continue
        rows.extend(asyncio.run(measure(executable, root / "profiles", headless)))
    payload = {
        "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "machine": platform.platform(),
        "chrome": executable,
        "runs": rows,
    }
    destination = root / "results" / f"{datetime.now(timezone.utc):%Y-%m-%d}.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(destination)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
