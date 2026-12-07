#!/usr/bin/env python3
"""Run one Playwright or Patchright arm for the head-to-head benchmark."""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

CHROME = os.environ.get("BENCH_CHROME", "/home/renks/.zealium/browsers/chrome-linux64/chrome")
BENCH_ARGS = [
    "--window-size=1360,740",
    "--screen-info={0,0 1366x768}",
    "--enable-gpu",
    "--use-angle=vulkan",
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tool", choices=("playwright", "patchright"), required=True)
    parser.add_argument("--url", required=True)
    parser.add_argument("--script-file")
    parser.add_argument("--triggers-file")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    if args.tool == "patchright":
        from patchright.sync_api import sync_playwright
    else:
        from playwright.sync_api import sync_playwright

    result = {"tool": args.tool, "url": args.url, "error": None, "payload": None}
    started = time.monotonic()
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                headless=True, executable_path=CHROME, args=BENCH_ARGS
            )
            result["startup_ms"] = round((time.monotonic() - started) * 1000)
            page = browser.new_page(viewport={"width": 1360, "height": 740}, screen={"width": 1366, "height": 768})
            page.goto(args.url, wait_until="load", timeout=60000)
            time.sleep(3)
            if args.script_file:
                result["payload"] = page.evaluate(open(args.script_file, encoding="utf-8").read())
            if args.triggers_file:
                page.evaluate(open(args.triggers_file, encoding="utf-8").read())
                time.sleep(2)
                result["rows"] = page.evaluate(
                    "Array.from(document.querySelectorAll('tr')).map((r) => r.innerText)"
                )
            result["title"] = page.title()
            result["text"] = page.inner_text("body")[:12000]
            browser.close()
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"[:500]
    Path(args.out).write_text(json.dumps(result, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
