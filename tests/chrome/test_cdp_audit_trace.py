"""A normal run never sends a forbidden CDP method."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

import pytest

from zealium import Zealium

EXECUTABLE = os.environ.get("ZEALIUM_CHROME")

pytestmark = [
    pytest.mark.chrome,
    pytest.mark.skipif(not EXECUTABLE, reason="ZEALIUM_CHROME is not set"),
]

FORBIDDEN = {
    "Runtime.enable",
    "Console.enable",
    "Debugger.enable",
    "Log.enable",
    "Runtime.addBinding",
    "Runtime.compileScript",
    "Fetch.enable",
}


def test_normal_run_has_no_forbidden_methods(tmp_path, monkeypatch) -> None:
    audit = tmp_path / "cdp.jsonl"
    monkeypatch.setenv("ZEALIUM_CDP_AUDIT_FILE", str(audit))

    async def scenario() -> None:
        async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
            browser = await engine.open(engine.profile("audit"), headless=True)
            try:
                page = await browser.new_page()
                await page.goto("data:text/html,<p>audit</p>")
                await page.title()
                await page.content()
            finally:
                await browser.close()

    asyncio.run(scenario())
    methods = {
        json.loads(line)["method"]
        for line in Path(audit).read_text(encoding="utf-8").splitlines()
    }
    assert methods
    assert methods.isdisjoint(FORBIDDEN)
    assert "Page.navigate" in methods
