"""Storage and cookies survive a checkpoint into a fresh profile."""

from __future__ import annotations

import asyncio
import json
import os

import pytest

from zealium import Zealium
from zealium.agent import RunOptions, Step, TaskRunner, TaskSpec
from zealium.diagnostics.site import DoctorSite

EXECUTABLE = os.environ.get("ZEALIUM_CHROME")

pytestmark = [
    pytest.mark.chrome,
    pytest.mark.skipif(not EXECUTABLE, reason="ZEALIUM_CHROME is not set"),
]

TASK = TaskSpec(
    "storage",
    (
        Step("goto", url="SITE"),
        Step("eval", value="localStorage.setItem('k', 'v'); document.cookie = 'c=d; path=/'; 'set'"),
        Step("eval", value="localStorage.getItem('k')", key="local"),
        Step("eval", value="document.cookie", key="cookie"),
    ),
)


def test_checkpoint_restores_storage_into_a_fresh_profile(tmp_path) -> None:
    async def scenario() -> None:
        site = await DoctorSite(b"<!doctype html><html><body><h1>store</h1></body></html>").start()
        task = TaskSpec(
            "storage",
            tuple(
                Step(step.action, url=site.url, value=step.value, key=step.key)
                if step.url == "SITE"
                else step
                for step in TASK.steps
            ),
        )
        checkpoints = tmp_path / "cp"
        try:
            async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
                first = await engine.open(engine.profile("first"), headless=True)
                page = await first.new_page()
                try:
                    runner = TaskRunner(checkpoint_dir=checkpoints)
                    await runner.run(page, task, RunOptions(stop_after=2))
                finally:
                    await page.close()
                    await first.close()

                payload = json.loads((checkpoints / "storage.json").read_text())
                assert payload["storage"]["local"]["k"] == "v"
                assert any(cookie["name"] == "c" for cookie in payload["storage"]["cookies"])

                second = await engine.open(engine.profile("second"), headless=True)
                page = await second.new_page()
                try:
                    result = await TaskRunner(checkpoint_dir=checkpoints).resume(page, task)
                finally:
                    await page.close()
                    await second.close()
        finally:
            await site.close()
        assert result.values["local"] == "v"
        assert "c=d" in result.values["cookie"]

    asyncio.run(scenario())
