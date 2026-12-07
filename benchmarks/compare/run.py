#!/usr/bin/env python3
"""Head-to-head benchmark across browser automation tools.

Each arm runs in its own virtual environment. The harness starts a local
enterprise scenario page and, optionally, public detector pages, then records
startup time and detector outcomes for every tool.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from zealium.detection import redact
from zealium.diagnostics.enterprise import (
    CHECKS_SCRIPT,
    EnterpriseSite,
    evaluate_checks,
)

ARMS_DIR = Path(__file__).resolve().parent / "arms"
VENVS = Path(__file__).resolve().parent / ".venvs"
CHROME = os.environ.get("BENCH_CHROME", "/home/renks/.zealium/browsers/chrome-linux64/chrome")
CREEPJS = "https://abrahamjuliot.github.io/creepjs/"
REBROWSER = "https://bot-detector.rebrowser.net/"

TRIGGERS = r"""
(async () => {
  const called = [];
  for (const name of ['dummyFn', 'exposedFn']) {
    try { if (typeof window[name] === 'function') { window[name](); called.push(name); } }
    catch (error) { called.push(name + ':error'); }
  }
  try { document.getElementsByClassName('div'); called.push('mainWorldExecution'); }
  catch (error) { called.push('mainWorldExecution:error'); }
  try { document.getElementById('detections-json'); called.push('sourceUrlLeak'); }
  catch (error) { called.push('sourceUrlLeak:error'); }
  return called;
})()
"""


def arm_command(tool: str) -> list[str]:
    if tool == "zealium":
        return [sys.executable, str(ARMS_DIR / "zealium_arm.py")]
    python = VENVS / tool / "bin" / "python"
    command = [str(python), str(ARMS_DIR / f"{tool}_arm.py")]
    if tool in ("playwright", "patchright"):
        command += ["--tool", tool]
    return command


async def run_arm(tool: str, url: str, script: Path | None, triggers: Path | None) -> dict:
    with tempfile.TemporaryDirectory() as scratch:
        out = Path(scratch) / "out.json"
        command = arm_command(tool) + ["--url", url, "--out", str(out)]
        if script is not None:
            command += ["--script-file", str(script)]
        if triggers is not None:
            command += ["--triggers-file", str(triggers)]
        environment = dict(os.environ, BENCH_CHROME=CHROME)
        if tool == "zealium":
            environment["PYTHONPATH"] = str(ROOT / "src")
            command += ["--tool", "zealium"] if False else []
        try:
            completed = await asyncio.to_thread(
                subprocess.run, command, capture_output=True, text=True, timeout=180, env=environment
            )
        except subprocess.TimeoutExpired:
            return {"tool": tool, "url": url, "error": "timeout"}
        if not out.exists():
            return {
                "tool": tool,
                "url": url,
                "error": (completed.stderr or completed.stdout or "no output")[-500:],
            }
        try:
            return json.loads(out.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {
                "tool": tool,
                "url": url,
                "error": f"arm wrote no parseable JSON: {completed.stderr[-300:]}",
            }


def creepjs_metrics(text: str) -> dict:
    metrics = {}
    for label, key in (("like headless", "like_headless"), ("headless", "headless"), ("stealth", "stealth")):
        match = re.search(rf"(\d+)% {label}:", text)
        metrics[key] = int(match.group(1)) if match else None
    return metrics


STATUS = {"\U0001f7e2": "pass", "\U0001f534": "fail", "\U0001f7e1": "yellow", "\u26aa": "na"}


def rebrowser_metrics(text: str, rows: list[str] | None = None) -> dict:
    if rows:
        parsed = {}
        for row in rows:
            cell = str(row).strip()
            for icon, status in STATUS.items():
                if cell.startswith(icon):
                    name = cell[len(icon):].split("\t")[0].strip()
                    if name:
                        parsed[name] = status
                    break
        if parsed:
            return {
                "green": sum(v == "pass" for v in parsed.values()),
                "red": sum(v == "fail" for v in parsed.values()),
                "yellow": sum(v == "yellow" for v in parsed.values()),
                "not_run": sum(v == "na" for v in parsed.values()),
                "tests": parsed,
            }
    return {
        "green": text.count("\U0001f7e2"),
        "red": text.count("\U0001f534"),
        "yellow": text.count("\U0001f7e1"),
        "not_run": text.count("\u26aa"),
    }


async def main(args) -> int:
    results = {
        "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "machine": platform.platform(),
        "chrome": CHROME,
        "residential_proxy": False,
        "tools": args.tools,
        "runs": [],
    }
    site = await EnterpriseSite().start()
    try:
        with tempfile.TemporaryDirectory() as scratch:
            script = Path(scratch) / "scenario.js"
            script.write_text(CHECKS_SCRIPT, encoding="utf-8")
            triggers = Path(scratch) / "triggers.js"
            triggers.write_text(TRIGGERS, encoding="utf-8")
            for trial in range(1, args.trials + 1):
                for tool in args.tools:
                    run = {"tool": tool, "trial": trial, "scenario": None, "creepjs": None, "rebrowser": None}
                    scenario = await run_arm(tool, site.url, script, None)
                    run["startup_ms"] = scenario.get("startup_ms")
                    run["errors"] = [scenario["error"]] if scenario.get("error") else []
                    payload = scenario.get("payload")
                    if isinstance(payload, dict):
                        summary = evaluate_checks(payload)
                        details = {check["name"]: check["detail"] for check in summary["checks"]}
                        renderer = str(details.get("webgl_renderer") or "")
                        run["scenario"] = {
                            "score": summary["score"],
                            "passed": summary["passed"],
                            "total": summary["total"],
                            "failed": [check["name"] for check in summary["checks"] if not check["ok"]],
                            "checks": summary["checks"],
                            "renderer": renderer,
                            "gpu_ok": "swiftshader" not in renderer.lower(),
                        }
                    if args.public:
                        creep = await run_arm(tool, CREEPJS, None, None)
                        if creep.get("text"):
                            run["creepjs"] = creepjs_metrics(creep["text"])
                        if creep.get("error"):
                            run["errors"].append(creep["error"])
                        rebrowser = await run_arm(tool, REBROWSER, None, triggers)
                        if rebrowser.get("text") or rebrowser.get("rows"):
                            run["rebrowser"] = rebrowser_metrics(
                                rebrowser.get("text") or "", rebrowser.get("rows")
                            )
                        if rebrowser.get("error"):
                            run["errors"].append(rebrowser["error"])
                    results["runs"].append(run)
                    print(
                        tool,
                        trial,
                        run["scenario"],
                        run["creepjs"],
                        run["rebrowser"],
                        run["errors"][:1],
                    )
    finally:
        await site.close()
    results = json.loads(redact(json.dumps(results)))
    destination = Path(args.out) if args.out else Path(__file__).resolve().parent / "results" / f"{datetime.now():%Y-%m-%d}.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("written", destination)
    return 0


def cli() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--tools",
        nargs="+",
        default=["zealium", "playwright", "patchright", "nodriver", "camoufox"],
    )
    parser.add_argument("--trials", type=int, default=1)
    parser.add_argument("--public", action="store_true")
    parser.add_argument("--out")
    return parser.parse_args()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main(cli())))
