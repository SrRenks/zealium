"""Scheduler: isolated browsers, bounded concurrency."""

from __future__ import annotations

import asyncio
import os
from urllib.parse import quote

import pytest

from zealium import Zealium
from zealium.agent import Job, RateLimit, Scheduler, Step, TaskSpec
from zealium.diagnostics.site import DoctorSite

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


def test_scheduler_reports_rate_limit_stats(tmp_path) -> None:
    async def scenario() -> None:
        site = await DoctorSite(b"<!doctype html><html><body>ok</body></html>").start()
        try:
            async with Zealium(profiles_dir=tmp_path, executable=EXECUTABLE) as engine:
                scheduler = Scheduler(
                    engine,
                    concurrency=2,
                    checkpoint_dir=tmp_path / "cp",
                    limit=RateLimit(per_second=1000, burst=1),
                )
                task = TaskSpec("read", (Step("goto", url=site.url),))
                await scheduler.run([Job("one", task), Job("two", task)])
                assert scheduler.stats["completed"] == 2
                assert scheduler.stats["jobs"] == 2
                hosts = scheduler.stats["domains"]
                assert hosts["127.0.0.1"]["acquired"] == 2
        finally:
            await site.close()

    asyncio.run(scenario())
