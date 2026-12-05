"""Extension protocols accept external implementations."""

from __future__ import annotations

import asyncio

from zealium.protocols import ProxyProvider, SolveResult, Solver
from zealium.types import ProxySpec


class FakeSolver:
    async def solve(self, challenge, page) -> SolveResult:
        return SolveResult(token="token", solved_at=1.0)


class FakeProvider:
    def __init__(self) -> None:
        self.reported: list[bool] = []

    async def acquire(self, profile_name: str) -> ProxySpec:
        return ProxySpec(url="socks5://127.0.0.1:1080", username=profile_name)

    async def report(self, proxy: ProxySpec, ok: bool) -> None:
        self.reported.append(ok)


def test_solver_and_provider_signatures() -> None:
    async def scenario() -> None:
        solver: Solver = FakeSolver()
        result = await solver.solve(object(), object())
        assert result.token == "token"
        provider: ProxyProvider = FakeProvider()
        proxy = await provider.acquire("one")
        assert proxy.username == "one"
        await provider.report(proxy, True)

    asyncio.run(scenario())
