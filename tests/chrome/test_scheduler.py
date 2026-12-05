"""Scheduler: isolated browsers, bounded concurrency."""

from __future__ import annotations

import asyncio
import os
from urllib.parse import quote

import pytest

from zealium import Zealium
from zealium.agent import Job, Scheduler, Step, TaskSpec

EXECUTABLE = os.environ.get("ZEALIUM_CHROME")

pytestmark = [
    pytest.mark.chrome,
    pytest.mark.skipif(not EXECUTABLE, reason="ZEALIUM_CHROME is not set"),
]

HTML = "<!doctype html><html><body><p id='v'>value</p></body></html>"
URL = "data:text/html," + quote(HTML)
TASK = TaskSpec(
    "read",
    (
        Step("goto", url=URL),
        Step("extract", css="#v", key="value"),
    ),
)


def test_scheduler_runs_jobs_across_profiles(tmp_path) -> None:
    async def scenario() -> None:
        async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
            scheduler = Scheduler(engine, concurrency=2, checkpoint_dir=tmp_path / "cp")
            jobs = [
                Job("one", TASK),
                Job("two", TASK),
                Job("one", TASK),
            ]
            results = await scheduler.run(jobs)
        assert len(results) == 3
        assert all(result.values["value"] == "value" for result in results)

    asyncio.run(scenario())
