#!/usr/bin/env python3
"""Run the Zealium arm for the head-to-head benchmark."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import tempfile
import time
from pathlib import Path


async def run(args) -> dict:
    from zealium import Zealium

    result = {"tool": "zealium", "url": args.url, "error": None, "payload": None}
    started = time.monotonic()
    try:
        with tempfile.TemporaryDirectory() as root:
            async with Zealium(
                profiles_dir=Path(root),
                executable=os.environ.get("BENCH_CHROME"),
            ) as engine:
                browser = await engine.open(engine.profile("bench"), headless=True)
                result["startup_ms"] = round((time.monotonic() - started) * 1000)
                try:
                    page = await browser.new_page()
                    await page.goto(args.url, wait="load", timeout=60)
                    await asyncio.sleep(3)
                    if args.script_file:
                        result["payload"] = await page.evaluate(
                            open(args.script_file, encoding="utf-8").read()
                        )
                    if args.triggers_file:
                        await page.evaluate(open(args.triggers_file, encoding="utf-8").read())
                        await asyncio.sleep(2)
                        result["rows"] = await page.evaluate(
                            "Array.from(document.querySelectorAll('tr')).map((r) => r.innerText)"
                        )
                    result["title"] = await page.title()
                    result["text"] = str(
                        await page.evaluate("document.body ? document.body.innerText : ''")
                    )[:12000]
                finally:
                    await browser.close()
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"[:500]
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--script-file")
    parser.add_argument("--triggers-file")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    result = asyncio.run(run(args))
    Path(args.out).write_text(json.dumps(result, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
