#!/usr/bin/env python3
"""Run one Camoufox arm for the head-to-head benchmark."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--script-file")
    parser.add_argument("--triggers-file")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    from camoufox.sync_api import Camoufox

    result = {"tool": "camoufox", "url": args.url, "error": None, "payload": None}
    started = time.monotonic()
    try:
        with Camoufox(headless=True, main_world_eval=True, os="linux", locale="en-US") as browser:
            result["startup_ms"] = round((time.monotonic() - started) * 1000)
            page = browser.new_page()
            page.goto(args.url, wait_until="load", timeout=60000)
            time.sleep(3)
            if args.script_file:
                result["payload"] = page.evaluate(open(args.script_file, encoding="utf-8").read())
            if args.triggers_file:
                page.evaluate("mw: " + open(args.triggers_file, encoding="utf-8").read())
                time.sleep(2)
                result["rows"] = page.evaluate(
                    "Array.from(document.querySelectorAll('tr')).map((r) => r.innerText)"
                )
            result["title"] = page.title()
            result["text"] = page.inner_text("body")[:12000]
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"[:500]
    Path(args.out).write_text(json.dumps(result, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
