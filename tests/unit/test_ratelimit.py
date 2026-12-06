"""Token bucket timing and per-domain statistics."""

from __future__ import annotations

import asyncio

from zealium.agent.ratelimit import Domains, TokenBucket


def test_bucket_waits_when_empty() -> None:
    now = [0.0]
    sleeps: list[float] = []

    async def sleep(seconds: float) -> None:
        sleeps.append(seconds)
        now[0] += seconds

    bucket = TokenBucket(rate=1.0, capacity=1, clock=lambda: now[0], sleep=sleep)
    assert asyncio.run(bucket.take()) == 0.0
    waited = asyncio.run(bucket.take())
    assert round(waited, 6) == 1.0
    assert sleeps == [1.0]


def test_domains_are_independent_and_counted() -> None:
    now = [0.0]

    async def sleep(seconds: float) -> None:
        now[0] += seconds

    domains = Domains(rate=1.0, capacity=1, clock=lambda: now[0], sleep=sleep)

    async def scenario() -> None:
        await domains.acquire("https://a.test/one")
        await domains.acquire("https://b.test/one")
        await domains.acquire("https://a.test/two")

    asyncio.run(scenario())
    assert domains.stats["a.test"]["acquired"] == 2
    assert domains.stats["b.test"]["acquired"] == 1
    assert domains.stats["a.test"]["waited"] == 1.0
