#!/usr/bin/env python3
"""Summarise repeated benchmark runs with percentile bootstrap intervals."""

from __future__ import annotations

import json
import random
import statistics
import sys
from pathlib import Path


def bootstrap_mean(values: list[float], *, iterations: int = 5000, seed: int = 7) -> dict:
    """Return the mean and a 95 percent percentile interval."""

    if not values:
        return {"n": 0, "mean": None, "low": None, "high": None}
    rng = random.Random(seed)
    means = []
    for _ in range(iterations):
        sample = [rng.choice(values) for _ in values]
        means.append(statistics.fmean(sample))
    means.sort()
    low = means[int(0.025 * len(means))]
    high = means[int(0.975 * len(means)) - 1]
    return {
        "n": len(values),
        "mean": round(statistics.fmean(values), 4),
        "low": round(low, 4),
        "high": round(high, 4),
    }


def summarise(data: dict) -> dict:
    runs = data.get("runs") or []
    by_tool: dict[str, list[dict]] = {}
    for run in runs:
        by_tool.setdefault(str(run.get("tool")), []).append(run)

    scores = {
        tool: [
            float(run["scenario"]["score"])
            for run in tool_runs
            if isinstance(run.get("scenario"), dict)
        ]
        for tool, tool_runs in by_tool.items()
    }
    summary = {
        "tools": {},
        "paired": {},
        "trials": max((int(run.get("trial") or 0) for run in runs), default=0),
    }
    for tool, values in scores.items():
        headless = [
            float(run["creepjs"].get("headless") or 0)
            for run in by_tool[tool]
            if isinstance(run.get("creepjs"), dict)
        ]
        summary["tools"][tool] = {
            "scenario": bootstrap_mean(values),
            "creepjs_headless": bootstrap_mean(headless),
            "runs": len(values),
        }

    reference = "zealium"
    for tool in scores:
        if tool == reference or tool not in scores:
            continue
        diffs = []
        for index, value in enumerate(scores[tool]):
            if index < len(scores[reference]):
                diffs.append(value - scores[reference][index])
        summary["paired"][tool] = bootstrap_mean(diffs)

    return summary


def render(summary: dict) -> str:
    lines = [
        "| Tool | Scenario mean [95% CI] | CreepJS headless mean [95% CI] | Paired vs Zealium [95% CI] |",
        "|---|---|---|---|",
    ]
    for tool, values in summary["tools"].items():
        scenario = values["scenario"]
        headless = values["creepjs_headless"]
        paired = summary["paired"].get(tool, {"mean": None, "low": None, "high": None})
        scenario_text = f"{scenario['mean']} [{scenario['low']}, {scenario['high']}]"
        headless_text = f"{headless['mean']} [{headless['low']}, {headless['high']}]"
        paired_text = f"{paired['mean']} [{paired['low']}, {paired['high']}]"
        lines.append(f"| {tool} | {scenario_text} | {headless_text} | {paired_text} |")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    path = Path(argv[1] if len(argv) > 1 else "results.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    summary = summarise(data)
    print(render(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
