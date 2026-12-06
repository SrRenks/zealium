#!/usr/bin/env python3
"""Run one nodriver arm for the head-to-head benchmark."""

from __future__ import annotations

import asyncio
import argparse
import json
import os
import time
from pathlib import Path

CHROME = os.environ.get("BENCH_CHROME", "/home/renks/.zealium/browsers/chrome-linux64/chrome")


async def run(args) -> dict:
    import nodriver

    result = {"tool": "nodriver", "url": args.url, "error": None, "payload": None}
    started = time.monotonic()
    browser = None
    try:
        browser = await nodriver.start(
            headless=True,
            browser_executable_path=CHROME,
            browser_args=["--window-size=1360,740", "--screen-info={0,0 1366x768}", "--enable-gpu", "--use-angle=vulkan"],
        )
        result["startup_ms"] = round((time.monotonic() - started) * 1000)
        page = await browser.get(args.url)
        await asyncio.sleep(3)
        if args.script_file:
            script = open(args.script_file, encoding="utf-8").read()
            wrapped = "(async () => JSON.stringify(await (" + script + ")))()"
            raw = await page.evaluate(wrapped, await_promise=True, return_by_value=True)
            result["payload"] = json.loads(raw) if isinstance(raw, str) else None
        if args.triggers_file:
            script = open(args.triggers_file, encoding="utf-8").read()
            await page.evaluate(script, await_promise=True)
            await asyncio.sleep(2)
            rows_raw = await page.evaluate(
                "(async () => JSON.stringify(Array.from(document.querySelectorAll('tr')).map((r) => r.innerText)))()",
                await_promise=True,
                return_by_value=True,
            )
            result["rows"] = json.loads(rows_raw) if isinstance(rows_raw, str) else []
        result["title"] = str(page.title)
        result["text"] = await page.evaluate(
            "document.body ? document.body.innerText : ''",
            await_promise=True,
            return_by_value=True,
        )
        result["text"] = str(result["text"])[:12000]
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"[:500]
    finally:
        if browser is not None:
            try:
                browser.stop()
            except Exception:
                pass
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
