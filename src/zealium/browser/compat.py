"""Compatibility report for an externally supplied browser binary.

The engine accepts any Chrome-like executable. It does not ship or build a
patched browser; this check states what the binary is, so a user can decide
whether to trust it. It never downloads or modifies anything.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

_VERSION = re.compile(r"(?:Chrome|Chromium)(?: for Testing)?[/ ]([0-9][0-9.]*)")


def _is_executable(target: Path) -> bool:
    if os.name == "nt":
        return target.suffix.lower() in {".exe", ".bat", ".cmd"}
    return os.access(target, os.X_OK)


def verify_executable(path: str | Path) -> dict:
    """Inspect one binary and return a report without launching a browser."""

    target = Path(path).expanduser()
    report: dict = {
        "path": str(target),
        "exists": target.is_file(),
        "executable": _is_executable(target) if target.is_file() else False,
        "chrome_like": False,
        "version": None,
        "output": None,
        "supported": False,
        "notes": [],
    }
    if not report["exists"]:
        report["notes"].append("path does not exist")
        return report
    if not report["executable"]:
        report["notes"].append("path is not executable")
        return report
    try:
        completed = subprocess.run(
            [str(target), "--version"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        report["notes"].append(f"version probe failed: {exc}")
        return report
    output = (completed.stdout or completed.stderr or "").strip()
    report["output"] = output
    match = _VERSION.search(output)
    report["version"] = match.group(1) if match else None
    report["chrome_like"] = match is not None
    report["supported"] = report["chrome_like"]
    if not report["chrome_like"]:
        report["notes"].append("output does not look like Chrome or Chromium")
    else:
        report["notes"].append("external binary; verify its provenance and digest yourself")
    return report
