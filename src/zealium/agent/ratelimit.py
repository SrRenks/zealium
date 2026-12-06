"""Per-domain token buckets for scheduled work.

The limiter is deliberately simple: one bucket per host, refilled at a fixed
rate, and the caller waits when the bucket is empty. Stats expose what was
waited for, so a scheduler report can show where time went.
"""

from __future__ import annotations

import asyncio
import time
from typing import Callable
from urllib.parse import urlsplit


class TokenBucket:
    """A token bucket with an injectable clock and sleep, for tests."""

    def __init__(
        self,
        rate: float,
        capacity: int,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], object] = asyncio.sleep,
    ) -> None:
        if rate <= 0:
            raise ValueError("rate must be positive")
        self._rate = rate
        self._capacity = max(1, capacity)
        self._clock = clock
        self._sleep = sleep
        self._tokens = float(self._capacity)
        self._updated = clock()

    async def take(self) -> float:
        """Wait for one token and return the seconds spent waiting."""

        waited = 0.0
        while True:
            now = self._clock()
            self._tokens = min(
                float(self._capacity),
                self._tokens + (now - self._updated) * self._rate,
            )
            self._updated = now
            if self._tokens >= 1.0:
                self._tokens -= 1.0
                return waited
            delay = (1.0 - self._tokens) / self._rate
            await self._sleep(delay)
            waited += delay


class Domains:
    """Token buckets per host, plus acquisition statistics."""

    def __init__(
        self,
        rate: float,
        capacity: int,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], object] = asyncio.sleep,
    ) -> None:
        self._rate = rate
        self._capacity = capacity
        self._clock = clock
        self._sleep = sleep
        self._buckets: dict[str, TokenBucket] = {}
        self.stats: dict[str, dict[str, float]] = {}

    async def acquire(self, url: str) -> float:
        host = urlsplit(url).hostname or ""
        bucket = self._buckets.get(host)
        if bucket is None:
            bucket = TokenBucket(
                self._rate,
                self._capacity,
                clock=self._clock,
                sleep=self._sleep,
            )
            self._buckets[host] = bucket
        waited = await bucket.take()
        entry = self.stats.setdefault(host, {"acquired": 0.0, "waited": 0.0})
        entry["acquired"] += 1
        entry["waited"] = round(float(entry["waited"]) + waited, 3)
        return waited
