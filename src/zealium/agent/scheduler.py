"""Scheduler: run jobs across profiles with a concurrency cap.

Each job gets its own browser and profile, so a failure is isolated. The cap is
explicit; there is no unbounded fan-out behind the caller's back.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .task import TaskResult, TaskRunner, TaskSpec


@dataclass(frozen=True, slots=True)
class Job:
    profile: str
    task: TaskSpec


class Scheduler:
    """Runs jobs to completion, at most ``concurrency`` at a time."""

    def __init__(
        self,
        engine: Any,
        *,
        concurrency: int = 1,
        checkpoint_dir: Path | None = None,
    ) -> None:
        self._engine = engine
        self._limit = max(1, concurrency)
        self._checkpoint_dir = checkpoint_dir

    async def run(self, jobs: list[Job]) -> list[TaskResult]:
        semaphore = asyncio.Semaphore(self._limit)
        results: list[TaskResult | None] = [None] * len(jobs)

        async def one(index: int, job: Job) -> None:
            async with semaphore:
                browser = await self._engine.open(self._engine.profile(job.profile))
                try:
                    page = await browser.new_page()
                    runner = TaskRunner(checkpoint_dir=self._checkpoint_dir)
                    results[index] = await runner.run(page, job.task)
                    await page.close()
                finally:
                    await browser.close()

        await asyncio.gather(*(one(index, job) for index, job in enumerate(jobs)))
        return [result for result in results if result is not None]
