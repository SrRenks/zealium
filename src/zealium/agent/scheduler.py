"""Scheduler: run jobs across profiles with a concurrency cap.

Each job gets its own browser. Jobs that share a profile are serialized, because
one profile is one browser and one set of cookies. The cap is explicit; there is
no unbounded fan-out behind the caller's back.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .ratelimit import Domains
from .task import TaskResult, TaskRunner, TaskSpec


@dataclass(frozen=True, slots=True)
class Job:
    profile: str
    task: TaskSpec


@dataclass(frozen=True, slots=True)
class RateLimit:
    per_second: float
    burst: int = 1


class Scheduler:
    """Runs jobs to completion, at most ``concurrency`` at a time."""

    def __init__(
        self,
        engine: Any,
        *,
        concurrency: int = 1,
        checkpoint_dir: Path | None = None,
        headless: bool = True,
        limit: RateLimit | None = None,
    ) -> None:
        self._engine = engine
        self._limit = max(1, concurrency)
        self._checkpoint_dir = checkpoint_dir
        self._headless = headless
        self._domains = Domains(limit.per_second, limit.burst) if limit else None
        self.stats: dict[str, object] = {"jobs": 0, "completed": 0, "failed": 0}

    async def run(self, jobs: list[Job]) -> list[TaskResult]:
        semaphore = asyncio.Semaphore(self._limit)
        locks: dict[str, asyncio.Lock] = {}
        results: list[TaskResult | None] = [None] * len(jobs)
        self.stats["jobs"] = len(jobs)

        async def one(index: int, job: Job) -> None:
            async with semaphore:
                lock = locks.setdefault(job.profile, asyncio.Lock())
                async with lock:
                    try:
                        results[index] = await self._run_job(job)
                    except Exception:
                        self.stats["failed"] = int(self.stats["failed"]) + 1
                        raise
                    else:
                        self.stats["completed"] = int(self.stats["completed"]) + 1

        await asyncio.gather(*(one(index, job) for index, job in enumerate(jobs)))
        if self._domains is not None:
            self.stats["domains"] = self._domains.stats
        return [result for result in results if result is not None]

    async def _run_job(self, job: Job) -> TaskResult:
        browser = await self._engine.open(
            self._engine.profile(job.profile), headless=self._headless
        )
        try:
            page = await browser.new_page()
            try:
                runner = TaskRunner(checkpoint_dir=self._checkpoint_dir, limiter=self._domains)
                return await runner.run(page, job.task)
            finally:
                await page.close()
        finally:
            await browser.close()
